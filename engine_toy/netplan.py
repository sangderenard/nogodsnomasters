"""Addressing, switching tables and reachability for the machines' networks.

Every RJ45 carries its addressing (PortAddress): its MAC, how it gets its address (DHCP or static), its IP and
prefix, its gateway, its VLAN, and its LOOPBACK map: a real port on the host's loopback (127.0.0.1:<port>) that
stands for the machine's sim address. A request reaches a machine by its sim IP; the host's own traffic reaches
it on the loopback port, and the system's loopback and the machines' tables do the work. Nothing is
forwarded byte by byte here.

A switch holds TABLES that decide who reaches whom, not traffic:
  ports       each port an access port on one VLAN, or a trunk carrying several (the uplink)
  MAC table   learnt: which MAC was last seen on which port and VLAN, aged out after `aging_s`
  DHCP        per subnet: a pool, reservations by MAC (a machine always gets its address), leases
  SVIs        a layer-3 switch's address on each VLAN: the gateway between subnets
  ACLs        on routed traffic only (between subnets), first match wins, then the default

Subnetting rules (reach()):
  same subnet, same VLAN        reachable directly (layer 2), no gateway involved
  same subnet, different VLANs  unreachable: a misconfiguration (an address on the wrong VLAN)
  different subnets             reachable only through the source's gateway, which must be in its own subnet and
                                be the switch's SVI on its VLAN; the switch needs an SVI on the destination's
                                VLAN too, and its ACLs must permit the traffic
  an address outside every subnet, or none (no lease): unreachable

Python here is the plan and its reference: the nodus side holds these tables as a row's state.
"""
from __future__ import annotations

import ipaddress as ipa
from dataclasses import dataclass, field

import network

SITE = "10.40.0.0/16"                    # every sim address is under it
LOOPBACK_HOST, LOOPBACK_BASE = "127.0.0.1", 40000


def loopback_port(ip, site=SITE):
    """The host loopback port that stands for a sim address: LOOPBACK_BASE plus its offset in the site."""
    off = int(ipa.ip_address(ip)) - int(ipa.ip_network(site).network_address)
    port = LOOPBACK_BASE + off
    if not 0 <= off or port > 65535:
        raise ValueError(f"{ip} has no loopback port under {site} from {LOOPBACK_BASE}")
    return port


@dataclass
class Subnet:
    name: str
    cidr: str
    vlan: int
    gateway: str = ""                    # the SVI's address on this subnet ("" : no routing out of it)
    pool: tuple = (100, 199)             # DHCP pool: host numbers
    lease_s: int = 86400

    @property
    def net(self):
        return ipa.ip_network(self.cidr)

    def __post_init__(self):
        if self.gateway and ipa.ip_address(self.gateway) not in self.net:
            raise ValueError(f"{self.name}: gateway {self.gateway} is not in {self.cidr}")

    def host(self, n):
        ip = self.net.network_address + n
        if ip not in self.net or ip in (self.net.network_address, self.net.broadcast_address):
            raise ValueError(f"{self.name}: host {n} is not usable in {self.cidr}")
        return str(ip)


@dataclass
class PortAddress:
    """What an RJ45 carries: its addressing and its loopback map."""
    machine: str
    port: str
    mac: str
    vlan: int
    mode: str = "dhcp"                   # dhcp or static
    ip: str = ""
    prefix: int = 0
    gateway: str = ""
    lease: int = 0                       # seconds, for a DHCP address

    @property
    def loopback(self):
        return (LOOPBACK_HOST, loopback_port(self.ip)) if self.ip else None

    def record(self):
        lb = self.loopback
        return {"machine": self.machine, "port": self.port, "mac": self.mac, "vlan": self.vlan, "mode": self.mode,
                "ip": self.ip, "prefix": self.prefix, "gateway": self.gateway, "lease_s": self.lease,
                "loopback": f"{lb[0]}:{lb[1]}" if lb else ""}


@dataclass
class Acl:
    action: str                          # permit or deny
    src: str = "any"                     # a CIDR or "any"
    dst: str = "any"
    port: object = "any"                 # a destination port or "any"

    def matches(self, src, dst, port):
        def inside(ip, spec):
            return spec == "any" or ipa.ip_address(ip) in ipa.ip_network(spec)
        return inside(src, self.src) and inside(dst, self.dst) and self.port in ("any", port)


@dataclass
class Lease:
    mac: str
    ip: str
    subnet: str
    reserved: bool
    expires: float


class Dhcp:
    """A switch's DHCP server: a pool per subnet, reservations by MAC, leases."""

    def __init__(self, subnets, reservations=None):
        self.subnets = {s.vlan: s for s in subnets}
        self.reservations = dict(reservations or {})     # mac -> ip
        self.leases: dict[str, Lease] = {}

    def offer(self, mac, vlan, now=0.0):
        sub = self.subnets.get(vlan)
        if sub is None:
            raise LookupError(f"no DHCP scope on VLAN {vlan}")
        if mac in self.reservations:
            ip = self.reservations[mac]
            if ipa.ip_address(ip) not in sub.net:
                raise ValueError(f"{mac}'s reservation {ip} is not on VLAN {vlan} ({sub.cidr})")
            lease = Lease(mac, ip, sub.name, True, now + sub.lease_s)
        elif mac in self.leases and self.leases[mac].subnet == sub.name:
            lease = self.leases[mac]
            lease.expires = now + sub.lease_s
        else:
            taken = {l.ip for l in self.leases.values() if l.expires > now} | set(self.reservations.values())
            ip = next((sub.host(n) for n in range(sub.pool[0], sub.pool[1] + 1) if sub.host(n) not in taken), None)
            if ip is None:
                raise RuntimeError(f"VLAN {vlan}'s pool is exhausted")
            lease = Lease(mac, ip, sub.name, False, now + sub.lease_s)
        self.leases[mac] = lease
        return lease

    def release(self, mac):
        self.leases.pop(mac, None)


@dataclass
class Switch:
    name: str
    ports: dict = field(default_factory=dict)     # n -> {"vlan": v} (access) or {"trunk": (v, ...)}
    wiring: dict = field(default_factory=dict)    # n -> "machine.port"
    svi: dict = field(default_factory=dict)       # vlan -> its address (layer 3: the subnets' gateway)
    acl: list = field(default_factory=list)       # on routed traffic, first match wins
    acl_default: str = "deny"
    dhcp: Dhcp | None = None
    aging_s: float = 300.0
    macs: dict = field(default_factory=dict)      # mac -> (port, vlan, last seen)

    def vlans(self, n):
        p = self.ports[n]
        return tuple(p["trunk"]) if "trunk" in p else (p["vlan"],)

    def learn(self, mac, n, vlan, now):
        self.macs[mac] = (n, vlan, now)

    def age(self, now):
        for m in [m for m, (_n, _v, t) in self.macs.items() if now - t > self.aging_s]:
            del self.macs[m]

    def permits(self, src, dst, port):
        for rule in self.acl:
            if rule.matches(src, dst, port):
                return rule.action == "permit", rule
        return self.acl_default == "permit", None

    def record(self):
        return {"name": self.name,
                "ports": {str(n): dict(p, wired=self.wiring.get(n, "")) for n, p in sorted(self.ports.items())},
                "svi": {str(v): a for v, a in self.svi.items()},
                "acl": [vars(a) for a in self.acl], "acl_default": self.acl_default,
                "dhcp_reservations": dict(self.dhcp.reservations) if self.dhcp else {}}


class Unreachable(Exception):
    pass


class Network:
    def __init__(self, subnets, switch: Switch):
        self.subnets = list(subnets)
        self.switch = switch
        self.addresses: dict[str, PortAddress] = {}
        self.clock = 0.0

    def subnet_of(self, ip):
        a = ipa.ip_address(ip)
        return next((s for s in self.subnets if a in s.net), None)

    def join(self, machine, port, switch_port, static=None):
        """Plug a machine's port into the switch and give it its address: `static` an IP it is set to, else
        DHCP from the scope on its port's VLAN (its reservation if it has one)."""
        if switch_port not in self.switch.ports:
            raise ValueError(f"{self.switch.name} has no port {switch_port}")
        if self.switch.wiring.get(switch_port, f"{machine}.{port}") != f"{machine}.{port}":
            raise ValueError(f"{self.switch.name} port {switch_port} is {self.switch.wiring[switch_port]}'s")
        vlan = self.switch.vlans(switch_port)[0]
        mac = network.mac(f"{machine}.{port}")
        self.switch.wiring[switch_port] = f"{machine}.{port}"
        pa = PortAddress(machine, port, mac, vlan)
        sub = next(s for s in self.subnets if s.vlan == vlan)
        if static:
            if ipa.ip_address(static) not in sub.net:
                raise ValueError(f"{machine}: {static} is not on VLAN {vlan}'s subnet {sub.cidr}")
            pa.mode, pa.ip = "static", static
        else:
            lease = self.switch.dhcp.offer(mac, vlan, self.clock)
            pa.ip, pa.lease = lease.ip, sub.lease_s
        pa.prefix, pa.gateway = sub.net.prefixlen, sub.gateway
        self.addresses[machine] = pa
        self.switch.learn(mac, switch_port, vlan, self.clock)
        return pa

    def port_of(self, machine):
        want = f"{machine}.{self.addresses[machine].port}"
        return next(n for n, w in self.switch.wiring.items() if w == want)

    def reach(self, a, b, port=80):
        """(ok, why) for machine `a` reaching machine `b` on `port`, by the subnetting rules."""
        pa, pb = self.addresses.get(a), self.addresses.get(b)
        if pa is None or pb is None or not pa.ip or not pb.ip:
            return False, f"{a if pa is None or not pa.ip else b} has no address"
        sa, sb = self.subnet_of(pa.ip), self.subnet_of(pb.ip)
        if sa is None or sb is None:
            return False, f"{pa.ip if sa is None else pb.ip} is in no subnet"
        if sa is sb:
            if pa.vlan != pb.vlan:
                return False, f"{a} and {b} share {sa.cidr} but sit on VLANs {pa.vlan} and {pb.vlan}"
            return True, f"direct on {sa.cidr} (VLAN {pa.vlan})"
        if not pa.gateway:
            return False, f"{a} has no gateway out of {sa.cidr}"
        if self.switch.svi.get(pa.vlan) != pa.gateway:
            return False, f"{a}'s gateway {pa.gateway} is not the switch's address on VLAN {pa.vlan}"
        if pb.vlan not in self.switch.svi:
            return False, f"the switch routes nothing onto VLAN {pb.vlan}"
        ok, rule = self.switch.permits(pa.ip, pb.ip, port)
        by = f"ACL {rule.action} {rule.src} -> {rule.dst}" if rule else f"ACL default {self.switch.acl_default}"
        if not ok:
            return False, f"{sa.cidr} -> {sb.cidr} refused ({by})"
        return True, f"routed {sa.cidr} -> {sb.cidr} via {pa.gateway} ({by})"

    def request(self, a, b, port=80):
        """A request from `a` to `b`: refused (Unreachable) unless reach() allows it; the switch learns both MACs
        on their ports as the frames pass."""
        ok, why = self.reach(a, b, port)
        if not ok:
            raise Unreachable(f"{a} -> {b}: {why}")
        for m in (a, b):
            pa = self.addresses[m]
            self.switch.learn(pa.mac, self.port_of(m), pa.vlan, self.clock)
        return why

    def loopback(self):
        """The host's loopback map: (host, port) -> (machine, sim ip, 80)."""
        return {pa.loopback: (m, pa.ip, 80) for m, pa in self.addresses.items() if pa.ip}

    def by_loopback(self, port):
        for (host, p), (m, ip, sp) in self.loopback().items():
            if p == int(port):
                return m, ip, sp
        raise Unreachable(f"no machine on {LOOPBACK_HOST}:{port}")

    def records(self):
        return {"subnets": [vars(s) for s in self.subnets], "switch": self.switch.record(),
                "ports": {m: pa.record() for m, pa in self.addresses.items()}}


# ------------------------------------------------------------------------------------------ the fabricator's network
#: the fabricator's subnets: the machines on VLAN 10, the power and management devices on VLAN 20
FAB = Subnet("fab", "10.40.0.0/24", 10, gateway="10.40.0.1")
MGMT = Subnet("mgmt", "10.40.1.0/24", 20, gateway="10.40.1.1")
#: which VLAN each machine's port is on (the rest: fab), and the ones set statically (servers are)
VLAN_OF = {"pdu": 20}
STATIC = {"server"}


def fabricator():
    """The fabricator rack's network: a layer-3 switch with an SVI on each VLAN, DHCP with a reservation for
    every machine in network.FABRICATOR (its host number on its subnet), the server set statically. The ACLs
    let only the server reach the management VLAN, and the management VLAN answer only the server."""
    subnets = (FAB, MGMT)
    by_vlan = {s.vlan: s for s in subnets}
    reservations = {}
    for machine, port, host in network.FABRICATOR:
        if machine not in STATIC:
            reservations[network.mac(f"{machine}.{port}")] = by_vlan[VLAN_OF.get(machine, 10)].host(host)
    sw = Switch("switch", dhcp=Dhcp(subnets, reservations), svi={s.vlan: s.gateway for s in subnets},
                acl=[Acl("permit", f"{FAB.host(10)}/32", MGMT.cidr),
                     Acl("permit", MGMT.cidr, f"{FAB.host(10)}/32"),
                     Acl("deny", FAB.cidr, MGMT.cidr), Acl("deny", MGMT.cidr, FAB.cidr)])
    for k, (machine, _port, _host) in enumerate(network.FABRICATOR):
        sw.ports[k + 1] = {"vlan": VLAN_OF.get(machine, 10)}
    sw.ports[9] = {"trunk": (10, 20)}                       # the uplink carries both
    net = Network(subnets, sw)
    for k, (machine, port, host) in enumerate(network.FABRICATOR):
        static = by_vlan[VLAN_OF.get(machine, 10)].host(host) if machine in STATIC else None
        net.join(machine, port, k + 1, static=static)
    return net


_FAB = None


def address_of(machine):
    """A fabricator machine's sim address (its reservation, or its static address)."""
    global _FAB
    if _FAB is None:
        _FAB = fabricator()
    for m, pa in _FAB.addresses.items():
        if m == machine or machine.endswith("-" + m) or machine.startswith(m + "-"):
            return pa.ip
    return None


def port_address(machine):
    global _FAB
    if _FAB is None:
        _FAB = fabricator()
    for m, pa in _FAB.addresses.items():
        if m == machine or machine.endswith("-" + m) or machine.startswith(m + "-"):
            return pa
    return None
