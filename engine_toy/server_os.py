"""The fabricator server's operating system: a job spooler, a file store and a shell at its console.

A prototype, and a chip: this is the server board's Python chip, in its socket on nodus's Python call-out row. Its
pins are the NIC's frames (REST requests out, answers in, through rest_chip.Router's contracts) and the console's
keyboard and video. It does three things:

  Store     the disk image's files (network.DiskImage: compressed through nodus's exec.zstd rows when written out):
            board files in /boards/<name>/, job files in /jobs/, the machines' contracts in /etc/rest/
  Spooler   runs jobs: a job is a text file of steps, one a line,
                PUT <machine> <path> <value>          a control written over REST
                WAIT <machine> <path> <value>         hold until a GET there answers that value
                # ...                                 a note
            every step checked against the machine's contract (an unknown path, a wrong type is refused when the
            job is submitted, not half way through). A turn does at most the TickPolicy's budget of requests.
  Shell     what someone who walks up to the monitor and types gets: help, ls, cat, machines, ping, get, put,
            power, vent, fume, fab, jobs, submit, cancel, backend, sh, ...

Backends, so the same server can front a real machine later:
  sim       everything in here; `sh` has no system under it
  wsl       `sh` runs in a WSL distribution:  wsl.exe -d <distro> -- sh -lc '<cmd>'
  docker    `sh` runs in a container:         docker exec -i <container> sh -lc '<cmd>'
The command line is built here; it runs only when the server is told it may (live=True) and the tool is there.
"""
from __future__ import annotations

import csv
import io
import json
import shlex
import shutil
import subprocess
from dataclasses import dataclass, field

import yaml

import fab_support
import netplan
import network
import pcb
import rest_chip

HOSTNAME = "fabsrv"
USER = "fab"


# ------------------------------------------------------------------------------------------ backends
@dataclass
class Backend:
    kind: str = "sim"                   # "sim", "wsl" or "docker"
    target: str = ""                    # the WSL distribution or the container
    live: bool = False                  # may it really run commands on the host?

    def argv(self, cmd: str):
        if self.kind == "wsl":
            return ["wsl.exe", "-d", self.target or "Ubuntu", "--", "sh", "-lc", cmd]
        if self.kind == "docker":
            return ["docker", "exec", "-i", self.target or "fabsrv", "sh", "-lc", cmd]
        return None

    def run(self, cmd: str):
        argv = self.argv(cmd)
        if argv is None:
            return ["sh: no system under this server (backend sim)"]
        if not self.live or shutil.which(argv[0]) is None:
            return ["would run: " + " ".join(shlex.quote(a) for a in argv)]
        done = subprocess.run(argv, capture_output=True, text=True, timeout=30)
        return (done.stdout + done.stderr).splitlines() or [f"exit {done.returncode}"]

    def describe(self):
        if self.kind == "sim":
            return "sim: in-process"
        return f"{self.kind}: {self.target or '(default)'}{'' if self.live else ' (not live)'}"


# ------------------------------------------------------------------------------------------ the disk image
class Store(pcb.Memory):
    """The server's disk: a disk memory chip (pcb.memory_chip, medium disk) holding its image's files by path."""

    def __init__(self, image: network.DiskImage):
        super().__init__(pcb.memory_chip("disk", "disk", image.size_bytes, image=image.name))
        self.image = image

    @property
    def files(self):
        return self.cells

    def put(self, path, text):
        self.write(path, text)

    def get(self, path):
        return self.cells[path]


# ------------------------------------------------------------------------------------------ jobs
@dataclass
class Step:
    op: str                             # "PUT" or "WAIT"
    machine: str
    path: str
    value: str
    note: str = ""


@dataclass
class Job:
    id: int
    name: str
    steps: list
    state: str = "queued"               # queued, running, waiting, done, failed, cancelled
    at: int = 0
    log: list = field(default_factory=list)


def parse_job(text):
    steps, note = [], ""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            note = line[1:].strip()
            continue
        words = line.split()
        if len(words) != 4 or words[0] not in ("PUT", "WAIT"):
            raise ValueError(f"not a step: {line!r}")
        steps.append(Step(*words, note=note))
        note = ""
    return steps


class Spooler:
    def __init__(self, server, budget=None):
        self.server = server
        self.jobs: list[Job] = []
        self.budget = budget or server.policy.requests_per_tick
        self.next_id = 1
        self.sent_job = {}                                 # machine -> the /job path last sent it

    def submit(self, name, text):
        steps = parse_job(text)
        for s in steps:                                   # every step against its machine's contract, now
            method = "PUT" if s.op == "PUT" else "GET"
            self.server.router.route(self.server.address(s.machine), method, s.path,
                                     s.value if method == "PUT" else None)
        job = Job(self.next_id, name, steps)
        self.next_id += 1
        self.jobs.append(job)
        return job

    def tick(self):
        """One turn: at most `budget` requests across the jobs, oldest first, one job running at a time."""
        spent = 0
        for job in self.jobs:
            if job.state in ("done", "failed", "cancelled"):
                continue
            job.state = "running" if job.state == "queued" else job.state
            while spent < self.budget and job.at < len(job.steps):
                s = job.steps[job.at]
                if self.server.watchdog.busy(s.machine):
                    job.state = "waiting"                  # its machine is being power-cycled
                    break
                address = self.server.address(s.machine)
                try:
                    self.server.net.request("server", self.server.router.machines.get(address, address))
                except netplan.Unreachable as e:
                    job.state = "failed"
                    job.log.append(str(e))
                    break
                if s.op == "PUT":
                    self.server.request(address, "PUT", s.path, s.value)
                    if s.path == "/job":
                        self.sent_job[s.machine] = s.value
                    spent += 1
                    job.at += 1
                    job.state = "running"
                else:
                    got = self.server.request(address, "GET", s.path)
                    spent += 1
                    if _same(got, s.value):
                        # the lamp says done: the machine's state says whether done well
                        state = self.server.request(address, "GET", "/state")
                        spent += 1
                        if isinstance(state, dict) and state.get("fault"):
                            job.state = "failed"
                            job.log.append(f"{s.machine}: {state['fault']}")
                            break
                        job.at += 1
                        job.state = "running"
                    else:
                        job.state = "waiting"
                        break
            if job.at >= len(job.steps) and job.state != "failed":
                job.state = "done"
            break                                         # one job at a time: the machines are shared
        return spent


def _same(got, want):
    try:
        return float(got) == float(want)
    except (TypeError, ValueError):
        return str(got).lower() == str(want).lower()


# ------------------------------------------------------------------------------------------ the server
# ------------------------------------------------------------------------------------------ the watchdog
@dataclass
class WatchPolicy:
    silent_s: float = 20.0       # a machine whose heartbeat has not moved this long (or that does not answer) is hung
    off_s: float = 5.0           # its outlet held off this long
    boot_s: float = 2.0          # after power on, before its job is sent again
    resets: int = 2              # resets of one machine a job allows before it fails


class Watchdog:
    """The server watches the machines the running job uses: each answers GET /state with its controller's
    heartbeat. One whose heartbeat stops, or that stops answering, is power-cycled at its switched PDU outlet;
    once it has booted its job's files are sent again (its job memory is volatile) and the job resumes from the
    press it was waiting on. Its firmware's progress comes back from its EEPROM. A machine reset too often fails
    the job."""

    def __init__(self, server, policy=None):
        import fab_support
        self.server = server
        self.policy = policy or WatchPolicy()
        self.outlet = {m: k for k, m in fab_support.PDU_FEEDS.items()}
        self.seen = {}                  # machine -> (beat, clock when it last moved)
        self.cycling = {}               # machine -> (phase, clock the phase began)
        self.resets = {}                # (job id, machine) -> resets
        self.clock = 0.0
        self.log = []

    def busy(self, machine):
        return machine in self.cycling

    def _note(self, job, text):
        line = f"t={self.clock:.0f}s {text}"
        self.log.append(line)
        if job is not None:
            job.log.append(text)

    def tick(self, dt):
        self.clock += dt
        job = next((j for j in self.server.spooler.jobs if j.state not in ("done", "failed", "cancelled")), None)
        if job is None:
            return
        for m in dict.fromkeys(s.machine for s in job.steps):
            if m not in self.outlet:
                continue                                  # not on a switched outlet: nothing the server can do
            if m in self.cycling:
                self._cycle(job, m)
                continue
            try:
                st = self.server.request(self.server.address(m), "GET", "/state")
            except KeyError:
                continue
            except netplan.Unreachable:
                continue                                  # not the machine's fault: the network refuses
            if isinstance(st, dict) and "beat" not in st:
                continue                                  # it keeps no heartbeat: not watched
            beat = st.get("beat") if isinstance(st, dict) else None
            last = self.seen.get(m)
            if last is None or (beat is not None and beat != last[0]):
                self.seen[m] = (beat, self.clock)
            elif self.clock - last[1] >= self.policy.silent_s:
                n = self.resets.get((job.id, m), 0) + 1
                self.resets[(job.id, m)] = n
                if n > self.policy.resets:
                    job.state = "failed"
                    self._note(job, f"watchdog: {m} hung again after {n - 1} resets: job failed")
                    return
                why = "stopped answering" if beat is None else f"heartbeat stuck at {beat}"
                self._note(job, f"watchdog: {m} {why} for {self.clock - last[1]:.0f}s: power-cycling outlet "
                                f"{self.outlet[m]} (reset {n})")
                self.server.request(self.server.address("pdu"), "PUT", f"/controls/outlet_{self.outlet[m]}", 0)
                self.cycling[m] = ("off", self.clock)

    def _cycle(self, job, m):
        phase, since = self.cycling[m]
        if phase == "off" and self.clock - since >= self.policy.off_s:
            self.server.request(self.server.address("pdu"), "PUT", f"/controls/outlet_{self.outlet[m]}", 1)
            self.cycling[m] = ("boot", self.clock)
        elif phase == "boot" and self.clock - since >= self.policy.boot_s:
            path = self.server.spooler.sent_job.get(m)
            if path:
                self.server.request(self.server.address(m), "PUT", "/job", path)
            # back to the press the job was waiting on: the reset machine never took it
            if job.at < len(job.steps) and job.steps[job.at].op == "WAIT" and job.steps[job.at].machine == m \
                    and job.at > 0 and job.steps[job.at - 1].op == "PUT" and job.steps[job.at - 1].machine == m:
                job.at -= 1
            del self.cycling[m]
            self.seen.pop(m, None)
            self._note(job, f"watchdog: {m} back up, job re-sent, resuming at step {job.at + 1}")

    def table(self):
        rows = []
        for m, k in self.outlet.items():
            beat, t = self.seen.get(m, (None, self.clock))
            state = self.cycling[m][0] if m in self.cycling else ("watched" if m in self.seen else "idle")
            rows.append(f"{m:<11} outlet {k}  {state:<8} beat {beat if beat is not None else '-':<7} "
                        f"quiet {self.clock - t:5.1f}s")
        return rows + self.log[-4:]


# ------------------------------------------------------------------------------------------ chips to the programmer
class ChipDeploy:
    """At boot, every python chip on the machines' boards goes to the chip programmer: its contract and its
    source written to /chips/<machine>/<chip>/ on the disk, the programmer sent there (PUT /job) one chip at a
    time, its trial read back (GET /state) and kept as trial.yaml. `chips` at the console lists them: which can
    be compiled now and which stay python (and why)."""

    def __init__(self, server):
        import chip_programmer as cp
        self.server = server
        self.queue, self.results, self.waiting = [], {}, None
        procs = server.bus.procs() if hasattr(server.bus, "procs") else {}
        for machine, proc in procs.items():
            controller = getattr(proc, "controller", None)
            if controller is None:
                continue
            for chip in controller.chips().values():
                if chip.kind != "python":
                    continue
                d = f"/chips/{machine}/{chip.name}"
                rec = json.loads(json.dumps(cp.from_chip(chip, origin=chip.source).record(), default=str))
                rec["source"] = chip.source
                server.store.put(f"{d}/contract.yaml", yaml.safe_dump(rec, sort_keys=False))
                mod = chip.source.partition(":")[0]
                try:
                    import importlib
                    server.store.put(f"{d}/{mod}.py", open(importlib.import_module(mod).__file__).read())
                except (ImportError, OSError):
                    pass
                self.queue.append(d)

    def tick(self):
        if "programmer" not in {m for m in self.server.router.machines.values()}:
            return
        address = self.server.address("programmer")
        if self.waiting is not None:
            st = self.server.request(address, "GET", "/state")
            if not isinstance(st, dict):
                return                                     # no answer (its power is off): ask again later
            self.results[self.waiting] = st
            self.server.store.put(f"{self.waiting}/trial.yaml", yaml.safe_dump(
                {k: st[k] for k in ("chip", "source", "trial", "decisions")}, sort_keys=False))
            self.waiting = None
            return
        if self.queue:
            d = self.queue.pop(0)
            if self.server.request(address, "PUT", "/job", d) is not None:
                self.waiting = d
            else:
                self.queue.insert(0, d)

    def table(self):
        rows = []
        for d, st in self.results.items():
            refused = [x["call"] for x in st.get("decisions", []) if x["action"] == "reject"]
            hosts = [x["call"] for x in st.get("decisions", []) if x["action"] == "python_host_call"]
            why = f"  refused: {', '.join(refused)}" if refused else (f"  host calls: {', '.join(hosts)}" if hosts else "")
            rows.append(f"{d.removeprefix('/chips/'):<24} {st.get('trial', ''):<10} "
                        f"{len(st.get('decisions', []))} calls{why}")
        rows += [f"{d.removeprefix('/chips/'):<24} queued" for d in self.queue]
        if self.waiting:
            rows.append(f"{self.waiting.removeprefix('/chips/'):<24} in the programmer")
        return rows or ["no python chips"]


class Server:
    def __init__(self, manifests, bus, *, backend=None, image=None):
        self.router = rest_chip.Router(manifests)
        self.net = netplan.fabricator()                   # addresses, the switch's tables: who reaches whom
        self.manifests = {m["machine"]: m for m in manifests}
        self.bus = bus                                    # (machine, pin, value or None) -> answer
        self.backend = backend or Backend()
        _ifaces, _switch, srv = network.fabricator_network()
        self.store = Store(image or srv.image)
        self.policy = srv.tick
        self.spooler = Spooler(self)
        self.watchdog = Watchdog(self)
        self.shell = Shell(self)
        for m in manifests:
            self.store.put(f"/etc/rest/{m['machine']}.yaml", yaml.safe_dump(m, sort_keys=False))
        if hasattr(bus, "attach"):
            bus.attach(self)
        self.deploy = ChipDeploy(self)                    # every python chip to the programmer, from boot

    def address(self, who):
        if who in self.router.machines:
            return who
        if "." in who and self.net.zone is not None and not who.replace(".", "").isdigit():
            ip, _how = self.net.resolve("server", who)          # a DNS name, through the gateway
            if ip in self.router.machines:
                return ip
            raise KeyError(f"{who} is {ip}, which serves no manifest")
        for a, m in self.router.machines.items():
            if m == who or m.startswith(who + "-") or m.endswith("-" + who):
                return a
        raise KeyError(f"no machine {who}")

    def _up(self, machine):
        """Whether a machine's network port has power: off when its PDU outlet is off."""
        values = getattr(self.bus, "values", {})
        for k, m in fab_support.PDU_FEEDS.items():
            if m == machine:
                return bool(values.get(f"pdu.controls.outlet_{k}", 1))
        return True

    def request(self, address, method, path, value=None):
        """A request from the server's port: refused (netplan.Unreachable) unless the switch's tables let the
        server reach the machine, then routed to the machine's pin by its manifest."""
        target = self.router.machines.get(address, address)
        if target in self.net.addresses:
            self.net.request("server", target)
        machine, pin, v = self.router.route(address, method, path, value)
        return self.bus(machine, pin, v if method == "PUT" else None)

    def tick(self, dt=1.0):
        """One turn: the spooler's requests, the watchdog's rounds, then the machines' `dt` seconds of work."""
        spent = self.spooler.tick()
        self.deploy.tick()
        self.watchdog.tick(dt)
        for line in self.net.tick(dt, self._up):
            self.watchdog.log.append(f"t={self.net.clock:.0f}s net: {line}")
        if hasattr(self.bus, "step"):
            self.bus.step(dt)
        return spent


# ------------------------------------------------------------------------------------------ the shell
HELP = [
    "help                     this",
    "ls [dir]  cat <file>     the disk",
    "df  uname  whoami  ip    the server",
    "machines  ping <m>       the network",
    "net  leases  macs        subnets and ACLs, DHCP, the switch",
    "route <m>  loopback      reachability, host port map",
    "host <name|ip>  dns  zone  names: look up, gateway cache, the zone",
    "get <m> <path>           read a machine",
    "put <m> <path> <value>   drive a machine",
    "power <n> on|off         a switched outlet",
    "vent <m> on|off          a machine's hood fan",
    "fume on|off              the extractor",
    "fab <board>              spool a board's job",
    "stock  refill <key> <n>  the parts on hand",
    "board                    the board in work",
    "wait [turns]             run until the jobs finish",
    "jobs  submit <job>  cancel <id>",
    "watch                    the watchdog: heartbeats, resets",
    "chips                    python chips tried in the programmer",
    "tick [n]                 run the spooler",
    "backend [sim|wsl D|docker C]",
    "sh <cmd>                 on the backend",
    "clear  history",
]


class Shell:
    def __init__(self, server: Server):
        self.server = server
        self.transcript: list[str] = []
        self.history: list[str] = []

    @property
    def prompt(self):
        return f"{USER}@{HOSTNAME}:~$ "

    def type(self, line):
        """Someone at the keyboard types `line` and presses return: the screen gets the line and the answer."""
        self.transcript.append(self.prompt + line)
        self.history.append(line)
        try:
            out = self.run(line)
        except netplan.Unreachable as e:
            out = [f"unreachable: {e}"]
        except netplan.NameError_ as e:
            out = [f"host: {e}"]
        except (KeyError, ValueError) as e:
            out = [f"error: {e.args[0] if e.args else e}"]
        if out == ["\f"]:
            self.transcript = []
            out = []
        self.transcript += out
        return out

    def screen(self, rows=20, cols=64):
        lines = self.transcript[-(rows - 1):] + [self.prompt + "_"]
        return [ln[:cols] for ln in lines]

    def run(self, line):
        words = shlex.split(line)
        if not words:
            return []
        cmd, args = words[0], words[1:]
        s = self.server
        if cmd == "help":
            return HELP
        if cmd == "clear":
            return ["\f"]
        if cmd == "history":
            return [f"{i + 1:4d}  {h}" for i, h in enumerate(self.history)]
        if cmd == "ls":
            path = args[0] if args else "/"
            return s.store.ls(path) or [f"ls: {path}: empty"]
        if cmd == "cat":
            return s.store.get(args[0]).splitlines()
        if cmd == "df":
            im = s.store.image
            return [f"{im.name}  {im.size_bytes / 2 ** 30:.0f}G  used {s.store.used() / 1e3:.1f}k  "
                    f"{im.codec} via {im.pack_row}"]
        if cmd == "uname":
            return [f"fabsrv-os 0.1 ({s.backend.describe()})"]
        if cmd == "whoami":
            return [USER]
        if cmd == "ip":
            pa = s.net.addresses["server"]
            out = [f"eth0  {pa.ip}/{pa.prefix}  gw {pa.gateway}  vlan {pa.vlan}  {pa.mode}  mac {pa.mac}"]
            if pa.dns:
                out.append(f"      dns {pa.dns}  search {pa.domain}  name {pa.fqdn}")
            return out
        if cmd == "net":
            out = [f"{sub.name:<5} {sub.cidr:<15} vlan {sub.vlan:<3} gw {sub.gateway:<11} pool .{sub.pool[0]}-.{sub.pool[1]}"
                   for sub in s.net.subnets]
            out += [f"acl  {a.action:<6} {a.src:<15} -> {a.dst}" for a in s.net.switch.acl]
            return out + [f"acl  default {s.net.switch.acl_default} (routed traffic)"]
        if cmd == "leases":
            return [f"{l.ip:<12} {l.mac}  {'reserved' if l.reserved else 'pool'}  {l.subnet}"
                    for l in s.net.switch.dhcp.leases.values()] or ["no leases"]
        if cmd == "macs":
            wired = s.net.switch.wiring
            return [f"port {n:<2} vlan {v:<3} {mac}  {wired.get(n, '')}"
                    for mac, (n, v, _t) in sorted(s.net.switch.macs.items(), key=lambda t: t[1][0])]
        if cmd == "route":
            ok, why = s.net.reach("server", args[0])
            return [f"server -> {args[0]}: {'reachable' if ok else 'UNREACHABLE'}: {why}"]
        if cmd in ("host", "dig"):
            name = args[0]
            if name.replace(".", "").isdigit():
                fq, ttl = s.net.zone.reverse(name)
                return [f"{name} is {fq} (PTR, ttl {ttl})"]
            ip, how = s.net.resolve("server", name)
            return [f"{s.net.qualify('server', name)} is {ip}  [{how}]"]
        if cmd == "dns":
            z, res = s.net.zone, s.net.switch.resolver
            if z is None:
                return ["no domain hosted"]
            res.expire(s.net.clock)
            out = [f"zone {z.name} on {z.server}, serial {z.serial}, ttl {z.ttl}, "
                   f"{len(z.a)} names; gateway cache {len(res.cache)} ({res.hits} hits, {res.misses} misses)"]
            out += [f"  {n:<20} {ip or rc:<12} {t - s.net.clock:5.0f} s  {src}"
                    for n, (ip, t, rc, src) in sorted(res.cache.items())]
            return out
        if cmd == "zone":
            z = s.net.zone
            return [f"{n:<20} A   {ip}" for n, ip in sorted(z.a.items())] if z else ["no domain hosted"]
        if cmd == "loopback":
            return [f"{h}:{p:<6} -> {m:<11} {ip}:{sp}" for (h, p), (m, ip, sp) in sorted(s.net.loopback().items(),
                                                                                    key=lambda t: t[0][1])]
        if cmd == "machines":
            return [f"{a:<12} {m}" for a, m in sorted(s.router.machines.items(), key=lambda t: int(t[0].split('.')[-1]))]
        if cmd == "ping":
            a = s.address(args[0])
            s.request(a, "GET", "/state")
            return [f"{args[0]} ({a}): up"]
        if cmd == "get":
            return [f"{args[1]} = {s.request(s.address(args[0]), 'GET', args[1])}"]
        if cmd == "put":
            s.request(s.address(args[0]), "PUT", args[1], args[2])
            return [f"{args[1]} <- {args[2]}"]
        if cmd == "power":
            s.request(s.address("pdu"), "PUT", f"/controls/outlet_{int(args[0])}", "1" if args[1] == "on" else "0")
            return [f"outlet {args[0]} {args[1]}"]
        if cmd == "vent":
            s.request(s.address(args[0]), "PUT", "/controls/vent", "1" if args[1] == "on" else "0")
            return [f"{args[0]} vent {args[1]}"]
        if cmd == "fume":
            s.request(s.address("fume"), "PUT", "/controls/on", "1" if args[0] == "on" else "0")
            return [f"extractor {args[0]}"]
        if cmd == "fab":
            name = args[0]
            warn = []
            st, layouts = getattr(s.bus, "stock", None), getattr(s.bus, "layouts", {})
            if st is not None and name in layouts:
                design = layouts[name].design
                design.vias = len(layouts[name].vias)
                short = st.check(design)
                missing = [k for k, v in short.items() if v is None]
                if missing:
                    return [f"fab: nothing in stock is a {k}" for k in missing]
                warn = [f"short: {k} needs {n}, holds {h} (the job will hold there)" for k, (n, h) in short.items()]
            text = fab_job(s.store, name)
            s.store.put(f"/jobs/{name}.job", text)
            job = s.spooler.submit(name, text)
            return warn + [f"job {job.id} {name}: {len(job.steps)} steps queued"]
        if cmd == "submit":
            name = args[0]
            job = s.spooler.submit(name, s.store.get(f"/jobs/{name}.job"))
            return [f"job {job.id} {name}: {len(job.steps)} steps queued"]
        if cmd == "watch":
            return s.watchdog.table()
        if cmd == "chips":
            return s.deploy.table()
        if cmd == "jobs":
            return [f"{j.id:3d}  {j.name:<16} {j.state:<9} {j.at}/{len(j.steps)}" for j in s.spooler.jobs] or ["no jobs"]
        if cmd == "cancel":
            for j in s.spooler.jobs:
                if j.id == int(args[0]):
                    j.state = "cancelled"
                    return [f"job {j.id} cancelled"]
            return [f"no job {args[0]}"]
        if cmd == "stock":
            st = getattr(s.bus, "stock", None)
            return st.table() if st else ["no stock here (backend sim bus)"]
        if cmd == "refill":
            st = s.bus.stock
            st.items[args[0]].count += int(args[1])
            s.bus.assembler.refill()
            return [f"{args[0]}: {st.items[args[0]].count}"]
        if cmd == "board":
            return [f"{m}: {s.request(s.address(m), 'GET', '/state')}" for m in ("etcher", "assembler")]
        if cmd == "wait":
            cap = int(args[0]) if args else 20000
            n = 0
            while n < cap and any(j.state not in ("done", "failed", "cancelled") for j in s.spooler.jobs):
                s.tick()
                n += 1
            if any(j.state == "waiting" for j in s.spooler.jobs) and n >= cap:
                return [f"{n} turns: still waiting"]
            return [f"{n} turns ({n / 60:.1f} min)"] + [f"job {j.id} {j.state}  {' '.join(j.log)}"
                                                       for j in s.spooler.jobs]
        if cmd == "tick":
            n = int(args[0]) if args else 1
            spent = sum(s.tick() for _ in range(n))
            return [f"{n} turn(s), {spent} request(s)"]
        if cmd == "backend":
            if args:
                s.backend = Backend(args[0], args[1] if len(args) > 1 else "", s.backend.live)
            return [s.backend.describe()]
        if cmd == "sh":
            return s.backend.run(" ".join(args))
        return [f"{cmd}: command not found (try help)"]


# ------------------------------------------------------------------------------------------ the fab job
def fab_job(store: Store, board: str):
    """A board's job from its files on the disk: vent and extract, expose, develop, etch, rinse and drain the
    board in the etcher, then place and solder each part in the pick-and-place file in the assembler."""
    base = f"/boards/{board}/"
    pos = csv.reader(io.StringIO(store.get(f"{base}{board}-pos.csv")))
    next(pos, None)
    out = [f"# {board}: from {base}", f"PUT etcher /job {base.rstrip('/')}", f"PUT assembler /job {base.rstrip('/')}",
           "PUT fume /controls/on 1", "PUT etcher /controls/vent 1", "PUT etcher /controls/temp 0.625"]
    for stage in ("expose", "develop", "etch", "rinse", "drain"):
        out += [f"# etcher: {stage}", f"PUT etcher /controls/{stage} 1", f"WAIT etcher /indicators/{stage}_lamp 0"]
    out += ["PUT etcher /controls/vent 0",
            "# assembler: take the board, drill it, rivet its vias",
            "PUT assembler /controls/home 1", "WAIT assembler /indicators/home_lamp 0",
            "PUT assembler /controls/drill 1", "WAIT assembler /indicators/drill_lamp 0",
            "# assembler: print the legend before any part stands in its way",
            "PUT assembler /controls/print 1", "WAIT assembler /indicators/print_lamp 0",
            "PUT assembler /controls/vent 1"]
    for ref, value, *_ in filter(None, pos):
        out += [f"# {ref} {value}", "PUT assembler /controls/pick 1", "WAIT assembler /indicators/pick_lamp 0",
                "PUT assembler /controls/solder 1", "WAIT assembler /indicators/solder_lamp 0"]
    out += ["PUT assembler /controls/vent 0", "PUT fume /controls/on 0"]
    return "\n".join(out) + "\n"


class SimBus:
    """A stand-in for the machines until their steps run: it keeps each control's value, and a pressed button's
    lamp stays lit for `busy` reads, then goes out (the machine finished). Replaced by the machines' rows."""

    def __init__(self, busy=2):
        self.values: dict[str, object] = {}
        self.busy = busy
        self.left: dict[str, int] = {}

    def __call__(self, machine, pin, value):
        key = f"{machine}.{pin}"
        if value is not None:
            self.values[key] = value
            if pin.startswith("controls.") and _same(value, 1):
                self.left[f"{machine}.indicators.{pin.split('.', 1)[1]}_lamp"] = self.busy
            return value
        if key in self.left:
            self.left[key] -= 1
            if self.left[key] <= 0:
                del self.left[key]
            return 1 if key in self.left else 0
        return self.values.get(key, 0 if "indicators." in pin else "ready")
