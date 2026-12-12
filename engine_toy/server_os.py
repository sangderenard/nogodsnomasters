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

import shlex
import shutil
import subprocess
from dataclasses import dataclass, field

import yaml

import network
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
class Store:
    def __init__(self, image: network.DiskImage):
        self.image = image
        self.files: dict[str, str] = {}

    def put(self, path, text):
        self.files[path] = text

    def get(self, path):
        return self.files[path]

    def ls(self, path="/"):
        path = path.rstrip("/") + "/"
        names = set()
        for f in self.files:
            if f.startswith(path):
                rest = f[len(path):]
                names.add(rest.split("/", 1)[0] + ("/" if "/" in rest else ""))
        return sorted(names)

    def used(self):
        return sum(len(t) for t in self.files.values())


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
                address = self.server.address(s.machine)
                if s.op == "PUT":
                    self.server.request(address, "PUT", s.path, s.value)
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
class Server:
    def __init__(self, manifests, bus, *, backend=None, image=None):
        self.router = rest_chip.Router(manifests)
        self.manifests = {m["machine"]: m for m in manifests}
        self.bus = bus                                    # (machine, pin, value or None) -> answer
        self.backend = backend or Backend()
        _ifaces, _switch, srv = network.fabricator_network()
        self.store = Store(image or srv.image)
        self.policy = srv.tick
        self.spooler = Spooler(self)
        self.shell = Shell(self)
        for m in manifests:
            self.store.put(f"/etc/rest/{m['machine']}.yaml", yaml.safe_dump(m, sort_keys=False))
        if hasattr(bus, "attach"):
            bus.attach(self)

    def address(self, who):
        if who in self.router.machines:
            return who
        for a, m in self.router.machines.items():
            if m == who or m.startswith(who + "-") or m.endswith("-" + who):
                return a
        raise KeyError(f"no machine {who}")

    def request(self, address, method, path, value=None):
        machine, pin, v = self.router.route(address, method, path, value)
        return self.bus(machine, pin, v if method == "PUT" else None)

    def tick(self, dt=1.0):
        """One turn: the spooler's requests, then the machines' `dt` seconds of work."""
        spent = self.spooler.tick()
        if hasattr(self.bus, "step"):
            self.bus.step(dt)
        return spent


# ------------------------------------------------------------------------------------------ the shell
HELP = [
    "help                     this",
    "ls [dir]  cat <file>     the disk",
    "df  uname  whoami  ip    the server",
    "machines  ping <m>       the network",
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
            return [f"eth0  {s.address('server') if 'server' in s.manifests else '10.40.0.10'}/24"]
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
    pos = store.get(f"{base}{board}-pos.csv").splitlines()[1:]
    out = [f"# {board}: from {base}", f"PUT etcher /job {base.rstrip('/')}", f"PUT assembler /job {base.rstrip('/')}",
           "PUT fume /controls/on 1", "PUT etcher /controls/vent 1", "PUT etcher /controls/temp 0.625"]
    for stage in ("expose", "develop", "etch", "rinse", "drain"):
        out += [f"# etcher: {stage}", f"PUT etcher /controls/{stage} 1", f"WAIT etcher /indicators/{stage}_lamp 0"]
    out += ["PUT etcher /controls/vent 0",
            "# assembler: take the board, drill it, rivet its vias",
            "PUT assembler /controls/home 1", "WAIT assembler /indicators/home_lamp 0",
            "PUT assembler /controls/drill 1", "WAIT assembler /indicators/drill_lamp 0",
            "PUT assembler /controls/vent 1"]
    for row in pos:
        ref, value = row.split(",")[:2]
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
