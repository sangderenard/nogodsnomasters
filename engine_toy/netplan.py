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

Names (DNS), when a server is set to host a domain:
  zone        the server is AUTHORITATIVE for one zone (e.g. fab.lan): A records name -> address and PTR records
              address -> name. DHCP registers each machine's hostname in it as it hands out the address (dynamic
              DNS); a static address is registered when it is set. The server is the zone's one source of truth.
  forwarder   the gateway (the switch's SVI on each VLAN) is every machine's DNS server, handed out by DHCP with
              the zone as the search domain. It forwards names in the zone to the server and other names to its
              upstream (a higher server on the uplink), and CACHES each answer for its TTL, a "no such name"
              included (negative caching). It never copies the zone: its table is only what has been asked.
  lookup      a bare name gets the search domain appended; a name in no zone and with no upstream is SERVFAIL.

Leases run on the network's clock (tick()): a machine that is up renews at half its lease (T1); one that is
down cannot, and when its lease runs out its address is gone, its name leaves the zone and the gateway forgets
it. When it comes back up it asks DHCP again (its reservation, if it has one, gives it the same address).

Python here is the plan and its reference: the nodus side holds these tables as a row's state.
"""
from __future__ import annotations

import ipaddress as ipa
from dataclasses import dataclass, field

import network

SITE = "10.40.0.0/16"                    # every sim address is under it
LOOPBACK_HOST, LOOPBACK_BASE = "127.0.0.1", 40000
REST_SERVICE_PORT = 80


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
    dns: str = ""                        # its DNS server: the gateway, when the network has a zone
    domain: str = ""                     # its search domain
    hostname: str = ""

    @property
    def fqdn(self):
        return f"{self.hostname}.{self.domain}" if self.hostname and self.domain else ""

    @property
    def loopback(self):
        return (LOOPBACK_HOST, loopback_port(self.ip)) if self.ip else None

    def record(self):
        lb = self.loopback
        return {"machine": self.machine, "port": self.port, "mac": self.mac, "vlan": self.vlan, "mode": self.mode,
                "ip": self.ip, "prefix": self.prefix, "gateway": self.gateway, "lease_s": self.lease,
                "dns": self.dns, "domain": self.domain, "fqdn": self.fqdn,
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

    def renew(self, mac, now):
        lease = self.leases.get(mac)
        if lease is None or lease.expires <= now:
            return None
        sub = next(s for s in self.subnets.values() if s.name == lease.subnet)
        lease.expires = now + sub.lease_s
        return lease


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
    resolver: Resolver | None = None              # the gateway's DNS forwarder and cache, when there's a zone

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


class NameError_(LookupError):
    """A name that does not resolve: NXDOMAIN (no such name) or SERVFAIL (nobody to ask)."""

    def __init__(self, name, rcode, why):
        super().__init__(f"{name}: {rcode} ({why})")
        self.name, self.rcode, self.why = name, rcode, why


def _fq(name):
    return name.rstrip(".").lower()


@dataclass
class Zone:
    """A domain a server is authoritative for: A and PTR records, each with the zone's TTL."""
    name: str                                     # e.g. "fab.lan"
    server: str                                   # the machine hosting it
    ttl: int = 300
    negative_ttl: int = 60                        # how long a "no such name" may be cached (the SOA minimum)
    a: dict = field(default_factory=dict)         # fqdn -> ip
    ptr: dict = field(default_factory=dict)       # ip -> fqdn
    serial: int = 1

    def holds(self, name):
        n = _fq(name)
        return n == self.name or n.endswith("." + self.name)

    def register(self, host, ip):
        """Dynamic DNS: (re)point `host` at `ip`, replacing any old address and its PTR."""
        fqdn = f"{host}.{self.name}"
        old = self.a.get(fqdn)
        if old == ip:
            return fqdn
        if old:
            self.ptr.pop(old, None)
        for other in [f for f, i in self.a.items() if i == ip and f != fqdn]:   # an address has one name
            del self.a[other]
        self.a[fqdn], self.ptr[ip] = ip, fqdn
        self.serial += 1
        return fqdn

    def unregister(self, host):
        ip = self.a.pop(f"{host}.{self.name}", None)
        if ip:
            self.ptr.pop(ip, None)
            self.serial += 1

    def answer(self, name):
        """(ip, ttl) for a name in the zone, else NXDOMAIN."""
        n = _fq(name)
        if n in self.a:
            return self.a[n], self.ttl
        raise NameError_(n, "NXDOMAIN", f"no record in {self.name} (serial {self.serial})")

    def reverse(self, ip):
        if ip in self.ptr:
            return self.ptr[ip], self.ttl
        raise NameError_(ip, "NXDOMAIN", f"no PTR in {self.name}")


@dataclass
class Resolver:
    """The gateway's caching forwarder: zone -> the server hosting it, everything else -> upstream."""
    forwarders: dict = field(default_factory=dict)    # zone name -> Zone (asked on its server)
    upstream: object = None                           # a higher server: anything with .answer(name); None: none
    cache: dict = field(default_factory=dict)         # fqdn -> (ip or None, expires, rcode, source)
    hits: int = 0
    misses: int = 0

    def zone_for(self, name):
        return next((z for z in self.forwarders.values() if z.holds(name)), None)

    def expire(self, now):
        for n in [n for n, (_ip, t, _r, _s) in self.cache.items() if t <= now]:
            del self.cache[n]

    def flush(self, name=None):
        if name is None:
            self.cache.clear()
        else:
            self.cache.pop(_fq(name), None)


class Network:
    def __init__(self, subnets, switch: Switch):
        self.subnets = list(subnets)
        self.switch = switch
        self.addresses: dict[str, PortAddress] = {}
        self.clock = 0.0
        self.zone: Zone | None = None

    def host_domain(self, server, domain, upstream=None, ttl=300):
        """Make `server` authoritative for `domain`: the switch's gateways become caching forwarders to it
        (and to `upstream` for other names), DHCP hands out the gateway as DNS and the domain to search, and
        every machine already addressed is registered."""
        if server not in self.addresses:
            raise ValueError(f"{server} is not on the network")
        self.zone = Zone(_fq(domain), server, ttl)
        self.switch.resolver = Resolver({self.zone.name: self.zone}, upstream)
        for pa in self.addresses.values():
            self._register(pa)
        return self.zone

    def _register(self, pa):
        if self.zone is None or not pa.ip:
            return
        pa.dns, pa.domain, pa.hostname = pa.gateway, self.zone.name, pa.machine
        self.zone.register(pa.machine, pa.ip)

    def qualify(self, client, name):
        """A bare name gets the client's search domain."""
        n = _fq(name)
        pa = self.addresses.get(client)
        if "." not in n and pa is not None and pa.domain:
            return f"{n}.{pa.domain}"
        return n

    def resolve(self, client, name):
        """(ip, how) for `client` looking `name` up through its DNS server (its gateway): from the gateway's
        cache, else forwarded to the zone's server, or upstream; the answer, or the failure, is cached."""
        pa = self.addresses.get(client)
        res = self.switch.resolver
        if pa is None or not pa.dns or res is None:
            raise NameError_(name, "SERVFAIL", f"{client} has no DNS server")
        if self.switch.svi.get(pa.vlan) != pa.dns:
            raise NameError_(name, "SERVFAIL", f"{client}'s DNS {pa.dns} is not its gateway on VLAN {pa.vlan}")
        n = self.qualify(client, name)
        res.expire(self.clock)
        if n in res.cache:
            ip, t, rcode, src = res.cache[n]
            res.hits += 1
            if ip is None:
                raise NameError_(n, rcode, f"cached from {src}, {t - self.clock:.0f} s left")
            return ip, f"cache ({src}, {t - self.clock:.0f} s left)"
        res.misses += 1
        zone = res.zone_for(n)
        try:
            if zone is not None:
                srv = self.addresses.get(zone.server)
                if srv is None or not srv.ip or srv.vlan not in self.switch.svi:
                    raise NameError_(n, "SERVFAIL", f"{zone.name}'s server {zone.server} is not reachable")
                src = f"{zone.server} ({zone.name})"
                ip, ttl = zone.answer(n)
            elif res.upstream is not None:
                src = "upstream"
                ip, ttl = res.upstream.answer(n)
            else:
                raise NameError_(n, "SERVFAIL", "in no zone here and no upstream")
        except NameError_ as e:
            if e.rcode == "NXDOMAIN":
                neg = zone.negative_ttl if zone is not None else 60
                res.cache[n] = (None, self.clock + neg, e.rcode, src)
            raise
        res.cache[n] = (ip, self.clock + ttl, "NOERROR", src)
        return ip, f"forwarded to {src}, cached {ttl} s"

    def tick(self, dt, up=lambda machine: True):
        """Advance the clock by `dt`: machines that are up renew their leases at T1 (half the lease), expired
        leases lose their address and their name, and a machine that is up with no address asks DHCP again."""
        self.clock += dt
        now, dhcp, log = self.clock, self.switch.dhcp, []
        for m, pa in list(self.addresses.items()):
            if pa.mode != "dhcp":
                continue
            lease = dhcp.leases.get(pa.mac) if dhcp else None
            alive = up(m)
            if pa.ip and lease is not None:
                if alive and lease.expires - now <= pa.lease / 2:
                    dhcp.renew(pa.mac, now)
                elif lease.expires <= now:
                    dhcp.release(pa.mac)
                    if self.zone is not None:
                        self.zone.unregister(pa.hostname or m)
                    if self.switch.resolver is not None:
                        self.switch.resolver.flush(pa.fqdn)
                    log.append(f"{m}: lease on {pa.ip} expired")
                    pa.ip, pa.dns, pa.domain = "", "", ""
            elif not pa.ip and alive:
                n = self.port_of(m)
                fresh = self.join(m, pa.port, n)
                log.append(f"{m}: DHCP gave {fresh.ip}")
        if self.switch.resolver is not None:
            self.switch.resolver.expire(now)
        self.switch.age(now)
        return log

    def machine_at(self, ip):
        return next((m for m, pa in self.addresses.items() if pa.ip == ip), None)

    def target(self, client, b):
        """A machine named directly, or a DNS name `client` resolves to one."""
        if b in self.addresses:
            return b
        ip, _how = self.resolve(client, b)
        m = self.machine_at(ip)
        if m is None:
            raise Unreachable(f"{b} is {ip}, which is no machine on this network")
        return m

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
        old = self.addresses.get(machine)
        if old is not None and old.ip != pa.ip and self.switch.resolver is not None:
            self.switch.resolver.flush(old.fqdn)
        self.addresses[machine] = pa
        self._register(pa)
        self.switch.learn(mac, switch_port, vlan, self.clock)
        return pa

    def port_of(self, machine):
        want = f"{machine}.{self.addresses[machine].port}"
        return next(n for n, w in self.switch.wiring.items() if w == want)

    def reach(self, a, b, port=80):
        """(ok, why) for machine `a` reaching machine `b` (or a name it resolves) on `port`, by the subnetting
        rules."""
        if b not in self.addresses and self.zone is not None:
            try:
                b = self.target(a, b)
            except (NameError_, Unreachable) as e:
                return False, str(e)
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
        if b not in self.addresses and self.zone is not None:
            b = self.target(a, b)
        ok, why = self.reach(a, b, port)
        if not ok:
            raise Unreachable(f"{a} -> {b}: {why}")
        for m in (a, b):
            pa = self.addresses[m]
            self.switch.learn(pa.mac, self.port_of(m), pa.vlan, self.clock)
        return why

    def loopback(self):
        """The host's loopback map: (host, port) -> (machine, sim ip, 80)."""
        return {pa.loopback: (m, pa.ip, REST_SERVICE_PORT) for m, pa in self.addresses.items() if pa.ip}

    def by_loopback(self, port):
        for (host, p), (m, ip, sp) in self.loopback().items():
            if p == int(port):
                return m, ip, sp
        raise Unreachable(f"no machine on {LOOPBACK_HOST}:{port}")

    def records(self):
        out = {"subnets": [vars(s) for s in self.subnets], "switch": self.switch.record(),
               "ports": {m: pa.record() for m, pa in self.addresses.items()}}
        if self.zone is not None:
            out["zone"] = {"name": self.zone.name, "server": self.zone.server, "ttl": self.zone.ttl,
                           "serial": self.zone.serial, "a": dict(self.zone.a), "ptr": dict(self.zone.ptr)}
        return out


# ------------------------------------------------------------------------------------------ the fabricator's network
#: the fabricator's subnets: the machines on VLAN 10, the power and management devices on VLAN 20
FAB = Subnet("fab", "10.40.0.0/24", 10, gateway="10.40.0.1")
MGMT = Subnet("mgmt", "10.40.1.0/24", 20, gateway="10.40.1.1")
#: which VLAN each machine's port is on (the rest: fab), and the ones set statically (servers are)
VLAN_OF = {"pdu": 20}
STATIC = {"server"}
#: the domain the fabricator's server hosts ("" : no DNS, machines by address only)
DOMAIN = "fab.lan"


def fabricator(domain=DOMAIN, upstream=None):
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
    if domain:
        net.host_domain("server", domain, upstream)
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
