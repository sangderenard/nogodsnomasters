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

import copy
import csv
import json
import shlex
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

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

    def put_files(self, files):
        """Commit all files of a product after checking the drive's capacity."""
        if self.sealed:
            raise PermissionError(f"{self.name}: drive is read only")
        replaced = sum(self.size(self.cells[path]) for path in files if path in self.cells)
        free = self.capacity - self.used() + replaced
        if self.size(files) > free:
            raise MemoryError(f"{self.name}: fabrication files exceed {free} free bytes")
        self.cells.update(files)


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

    def validate(self, text):
        steps = parse_job(text)
        for s in steps:                                   # every step against its machine's contract, now
            method = "PUT" if s.op == "PUT" else "GET"
            self.server.router.route(self.server.address(s.machine), method, s.path,
                                     s.value if method == "PUT" else None)
        return steps

    def enqueue(self, name, steps):
        job = Job(self.next_id, name, steps)
        self.next_id += 1
        self.jobs.append(job)
        return job

    def submit(self, name, text):
        return self.enqueue(name,self.validate(text))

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
    def __init__(self, manifests, bus, *, backend=None, image=None, workbench_disk=None):
        self.router = rest_chip.Router(manifests)
        self.net = netplan.fabricator()                   # addresses, the switch's tables: who reaches whom
        self.manifests = {m["machine"]: m for m in manifests}
        self.bus = bus                                    # (machine, pin, value or None) -> answer
        self.backend = backend or Backend()
        if image is None and (disk := self.manifests.get("server",{}).get("disk_image")):
            image = network.DiskImage(**disk)
        _ifaces, _switch, srv = network.fabricator_network()
        self.store = Store(image or srv.image)
        self.policy = srv.tick
        self.spooler = Spooler(self)
        self.workbench_disk = Path(workbench_disk) if workbench_disk is not None else None
        self.panel_orders = {}
        from slime_chip import chip as slime_chip, equations as slime_equations

        self.wasm_chips = {"slime-core": (slime_chip, slime_equations)}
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
        if target in self.net.addresses and target != "server":
            self.net.request("server", target)
        machine, pin, v = self.router.route(address, method, path, value)
        if machine == "server" and pin == "jobs.submit":
            if not isinstance(v,dict) or set(v) != {"board_order"}:
                raise ValueError("Submit a Fabricator board order identity")
            return [job.id for job in self.accept_panel_order(v["board_order"])]
        if machine == "server" and pin == "jobs.queue":
            return [{"id":job.id,"name":job.name,"state":job.state,"at":job.at,"total":len(job.steps),
                     "log":list(job.log)} for job in self.spooler.jobs]
        return self.bus(machine, pin, v if method == "PUT" else None)

    def _fabrication_layout(self, layout):
        import board_layout

        if isinstance(layout,board_layout.Design):
            design = copy.deepcopy(layout)
            board_layout.place_edges(design)
            board_layout.pack(design)
            layout = board_layout.route(design)
        name = layout.design.name
        if layout.unrouted:
            raise ValueError(f"{name}: {len(layout.unrouted)} connections are still unrouted")
        if not any(part.requires_placement for part in layout.design.components):
            raise ValueError(f"{name}: no components for the assembler to place")
        return layout

    def fabricate(self, layout):
        """Route a workbench design or submit its finished layout to the machine job queue."""
        from fab_process import publish

        layout = self._fabrication_layout(layout)
        name = layout.design.name
        stock = self._board_stock(name,layout)
        path = publish(self,layout,pin_revision=True)
        return self.spool_board(name,path=path), stock

    def fabricate_simulation_card(self, machine, carrier, card, bindings, socket, implementation,
                                   *, library_row=None):
        """Pass a contracted Workbench card through the standard board order."""
        from workbench import design_simulation_card

        interface,_,layout = design_simulation_card(machine,carrier,card,bindings,socket,implementation,
                                                     library_row=library_row)
        job,stock = self.fabricate(layout)
        return job,stock,interface

    def fabricate_circuit(self, design, directory, *, rate, inputs, outputs, receipt=None):
        """Compile and queue the same routed workbench circuit."""
        from board_layout import fabrication_files, fabrication_key
        from workbench import compile_circuit

        layout = self._fabrication_layout(design)
        self._board_stock(layout.design.name,layout)
        revision = fabrication_key(fabrication_files(layout))
        product = {**compile_circuit(layout.design,directory,rate=rate,inputs=inputs,outputs=outputs),
                   "fabrication_key":revision}
        if receipt is not None:
            receipt.write_text(json.dumps(product,indent=2)+"\n",encoding="utf-8")
        job, stock = self.fabricate(layout)
        return job,stock,product

    def accept_panel_order(self, identity):
        """Load the sketchbook's pinned product and queue its machine REST steps as a batch."""
        from hashlib import sha256
        import re

        from board_layout import fabrication_files, fabrication_key
        from front_panel import circuit_file
        from workbench import panel_orders_directory, parse_panel_draft

        if not isinstance(identity,str) or not re.fullmatch(r"[a-f0-9]{64}",identity):
            raise ValueError("Select a Fabricator board order")
        if identity in self.panel_orders:
            return self.panel_orders[identity]
        if self.workbench_disk is None:
            raise ValueError("The Fabricator drive has no workbench mounted")
        order = panel_orders_directory(self.workbench_disk) / identity
        source = (order / "draft.json").read_bytes()
        _,draft = parse_panel_draft(json.loads(source))
        layouts = draft.order_layouts
        if not layouts:
            raise ValueError("The saved draft has no panel boards")
        placed_layouts, validated, board_records = [], [], []
        incoming = Store(self.store.image)
        for layout in layouts:
            self._board_stock(layout.design.name,layout)
            name = layout.design.name
            files = fabrication_files(layout)
            revision = fabrication_key(files)
            board_path = f"/boards/{revision}/{name}"
            job_path = f"/jobs/{name}.job"
            contents = {filename:(order / board_path[1:] / filename).read_bytes().decode("utf-8")
                        for filename in files}
            if contents != files:
                raise ValueError(f"{name}: board files differ from the saved revision")
            for filename, expected in circuit_file(layout).items():
                model = order / board_path[1:] / filename
                if model.is_file():  # Earlier orders did not ship an electrical design.
                    text = model.read_bytes().decode("utf-8")
                    if text != expected:
                        raise ValueError(f"{name}: circuit design differs from the saved panel")
                    contents[filename] = text
            incoming.put_files({f"{board_path}/{filename}":text for filename,text in contents.items()})
            text = (order / job_path[1:]).read_bytes().decode("utf-8")
            if text != fab_job(incoming,name,path=board_path):
                raise ValueError(f"{name}: fabrication steps differ from the saved revision")
            incoming.put(job_path,text)
            validated.append((name,self.spooler.validate(text)))
            placed_layouts.append((board_path,revision,layout))
            board_records.append({"name":name,"board":board_path,"job":job_path})
        digest = sha256(source+json.dumps(incoming.files,sort_keys=True).encode()).hexdigest()
        if identity != digest or json.loads((order / "order.json").read_bytes()) != {
            "machine":draft.catalogue_key,"boards":board_records,
        }:
            raise ValueError("The board order identity differs from its saved draft and jobs")
        self.store.put_files(incoming.files)
        for path,revision,layout in placed_layouts:
            self.bus.fabrication_keys[path] = revision
            self.bus.revision_layouts[revision] = layout
        jobs = tuple(self.spooler.enqueue(name,steps) for name,steps in validated)
        self.panel_orders[identity] = jobs
        return jobs

    def program(self, machine, board_name, chip_name, directory, *, jobs_dir, nodus_root,
                contract_id, port=None, wait_s=600.):
        """Program a chip on the design using the notebook files already on this drive."""
        import chip_programmer as cp

        board = next((board for board in machine.boards if board.name == board_name),None)
        chip = next((chip for chip in board.chips if chip.name == chip_name),None) if board else None
        if chip is None:
            raise ValueError(f"{machine.name}: {board_name} has no chip {chip_name}")
        if chip.kind != "python":
            raise ValueError(f"{machine.name}.{chip_name}: expected a Python chip on the board")
        self.address("programmer")
        self.net.request("server","programmer")
        if not self._up("programmer"):
            raise RuntimeError("The chip programmer is powered off")
        directory = directory.rstrip("/")
        request = json.loads(self.store.get(f"{directory}/request.json"))
        contract = self.store.get(f"{directory}/extraction-contract.yaml")
        source = f"{directory}/source.py"
        request.pop("source_path",None)
        if source in self.store.files or "source_text" not in request:
            request["source_text"] = self.store.get(source)
        programmed = self.bus.programmer.burn(cp.from_chip(chip),request,contract,jobs_dir=jobs_dir,
                                              nodus_root=nodus_root,contract_id=contract_id,
                                              port=cp.LINK_PORT if port is None else port,wait_s=wait_s)
        self.store.put(f"{directory}/{contract_id}.result.json",json.dumps(programmed.record()))
        return programmed

    def export_wasm(self, key):
        """Compile a chip from the Fabricator's catalogue to its workbench drive."""
        from chip_programmer import from_chip

        if key not in self.wasm_chips:
            raise ValueError("Choose a chip from wasm list")
        if self.workbench_disk is None:
            raise ValueError("Attach a Fabricator workbench drive")
        self.address("programmer")
        self.net.request("server", "programmer")
        if not self._up("programmer"):
            raise ValueError("The chip programmer is powered off")
        design, equations = self.wasm_chips[key]
        return self.bus.programmer.compile_wasm(from_chip(design()), equations(),
                                                self.workbench_disk / "workbench" / "wasm")

    def _board_stock(self, name, layout):
        stock = getattr(self.bus,"stock",None)
        if stock is None or layout is None:
            return []
        short = stock.check(layout.design,vias=len(layout.vias))
        missing = [key for key, count in short.items() if count is None]
        if missing:
            raise ValueError(f"{name}: stock catalogue has no {', '.join(missing)}")
        return [f"short: {key} needs {need}, holds {have}"
                for key, (need, have) in short.items()]

    def spool_board(self, name, *, path=None):
        """Queue the built-in etcher and assembler sequence using files on this drive."""
        text = fab_job(self.store,name,path=path)
        self.store.put(f"/jobs/{name}.job",text)
        return self.spooler.submit(name,text)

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


class PanelJobController:
    """The Fabricator Server's running board orders for one placed rack."""

    def __init__(self, drive, manifests):
        from uuid import uuid4
        from fab_process import FabBus

        controllers = {manifest["machine"]:pcb.machine_from_record(manifest["controller"])
                       for manifest in manifests if "controller" in manifest}
        if set(controllers) != {"etcher","assembler"}:
            raise ValueError("The Fabricator needs its placed etcher and assembler controllers")
        self.drive = drive
        self.manifests = manifests
        bus = FabBus(controllers=controllers,output_prefix=f"fabricator/output/{uuid4().hex}")
        self.server = Server(manifests,bus,workbench_disk=drive)
        self.address = self.server.address("server")
        self.elapsed = 0.
        self.written_outputs = 0
        self.sheet_order = ""
        self.sheet_plan = ""
        self.pcb_plan = ""
        self.harness_plan = ""
        self.circuit_orders = {}
        self.math_orders = {}
        self.console = Shell(self.server)
        self.print_library = None
        self.mail = None
        self.mail_order = 0
        self.dispatched_parcels = {}
        # The mill certificates are recoverable from the office's paid order book even if a
        # canvas is loaded after the card was interrupted. The cabinet refuses duplicate heats.
        import office_store
        raw_orders = [order for order in office_store.load_orders() if order.get("kind") == "raw stock"]
        self.stock_received = [record for order in raw_orders for record in order.get("stock_records", ())]
        self.mail_order = max((int(order["owner"].rsplit(" ", 1)[-1]) for order in raw_orders
                               if order["owner"].rsplit(" ", 1)[-1].isdigit()), default=0)

    def stock_command(self, command):
        """Fulfil office orders and receive dispatched parcels at this rack's placed bins."""
        from shlex import split

        from src.compiler.abstract_ui_tools import EntityInventory
        from stock import deliver_order

        placement = next(record for record in self.manifests if record["machine"] == "server")
        action,*args = split(command)
        if action == "dataset" and args in (["load"], ["next"]):
            from zipfile import BadZipFile
            from learning_chips import drive_batches
            if args == ["load"]:
                self.learning_batches = drive_batches(self.drive)
            if not hasattr(self,"learning_batches"):
                raise ValueError("Load a dataset first")
            try:
                return next(self.learning_batches, "END")
            except (EOFError, TypeError, BadZipFile) as error:
                raise ValueError("Invalid learning archive") from error
        if action == "math" and len(args) == 2:
            return self.math_command(*args)
        if action == "console" and len(args) == 1:
            return self.console_command(args[0])
        if action == "printer":
            return self.printer_command(*args)
        if action == "fabrication" and len(args) == 2:
            operation, name = args
            if operation == "state" and name in {"etcher","assembler"}:
                return str(self.server.request(self.server.address(name),"GET","/state"))
            if operation == "queue" and name and all(c.isascii() and (c.isalnum() or c in "_-") for c in name):
                job = self.server.spool_board(name)
                return f"OK Board order {job.id} queued for etching and assembly"
            raise ValueError("Use an existing board job name from the Fabricator disk")
        if action == "programmer" and len(args) == 2:
            return self.programmer_stock(placement,*args)
        if action == "programmer" and len(args) == 3 and args[0] == "submit":
            # Seat a blank for job args[1]; a math notebook (args[2] == "1") is prepared first.
            if args[2] == "1" and not (prepared := self.math_command("prepare",args[1])).startswith("OK "):
                return prepared
            return self.programmer_stock(placement,"reserve",args[1])
        if action == "programmer" and len(args) == 4 and args[0] == "settle":
            # Use or return the programmed IC; an adopted math card is then mapped. Replies "result\x1fmapping".
            settled = self.programmer_stock(placement,args[2],args[1])
            mapping = self.math_command("map",args[1]) if settled.startswith("OK ") and args[2] == "adopted" and args[3] == "1" else ""
            return f"{settled}\x1f{mapping}"
        if action == "count" and len(args) == 1:
            return str(self.server.bus.stock.items[args[0]].count)
        if not (mail_identity := placement.get("parts_mail")):
            raise ValueError("The office has no parts mail tray")
        if self.mail is None:
            self.mail = EntityInventory(mail_identity,"office")
        match action,args:
            case "order",[key,quantity] if key in __import__("house_stock").FORMS:
                # Raw stock from the mill, paid from the safe: a new heat with the mill's marks; its records wait
                # for the records cabinet's intake.
                import house_stock, office_store
                number = self.mail_order+1
                lines = {key:int(quantity)}
                mail, records = house_stock.deliver_stock_order(self.mail, str(number), lines,
                                                               received=self.server.bus.clock)
                office_store.buy_stock(lines, str(number), stock_records=records)
                self.mail = mail
                self.stock_received.extend(records)
                self.mail_order = number
                return f"OK Stock order {number} delivered to the office mail tray, heat {records[0]['heat']}"
            case "order",[key,quantity]:
                part = self.server.bus.stock.items.get(key)
                if part is None or part.held not in placement["stock_locations"]:
                    raise ValueError("This rack has no assigned supply point for that part")
                number = self.mail_order+1
                self.mail = deliver_order(self.mail,str(number),{key:int(quantity)})
                self.mail_order = number
                return f"OK Order {number} delivered to the office mail tray"
            case "offer",[after]:
                for parcel in self.mail.items:
                    number = int(parcel.entity.rsplit("/",2)[-2])
                    if number > int(after):
                        key = dict(parcel.properties)["catalogue_key"]
                        return f"{number} {json.dumps(parcel.entity)} {key} {parcel.quantity}"
                return "empty"
            case "take",[identity]:
                if identity not in self.dispatched_parcels:
                    parcel = self.mail.item(f"held:{identity}")
                    self.mail = self.mail.remove(parcel.identity)
                    self.dispatched_parcels[identity] = parcel
                return "OK Parcel collected"
            case "load",[identity,location]:
                if location not in placement["stock_locations"]:
                    raise ValueError("That supply point is unavailable on this rack")
                parcel = self.dispatched_parcels[identity]
                count = self.server.bus.receive_delivery(parcel,location,replay=True)
                return f"OK {location} has {count} in stock"
        raise ValueError("Unrecognized office stock command")

    def printer_command(self, operation, *args):
        from printed_parts import PrintLibrary

        if operation == "attach" and len(args) == 1:
            self.print_library = PrintLibrary(self.drive,args[0])
            return "OK Print library attached"
        if self.print_library is None:
            raise ValueError("The printer library is unavailable")
        if operation == "list" and len(args) == 3:
            source, page, query = args
            entries = self.print_library.entries(source,query)
            start = min(max(0,int(page))*4,max(0,((len(entries)-1)//4)*4))
            return "\n".join([f"{start//4} {(max(0,len(entries)-1))//4}",
                              *(f"{json.dumps(key)} {label[-54:]}" for key,label in entries[start:start+4])])
        if operation == "preview" and len(args) == 2:
            return self.print_library.preview(*args)
        if operation == "prepare" and len(args) == 2:
            revision,vertices,cost,duration,label = self.print_library.prepare(*args)
            return f"OK {revision} {vertices} {cost} {duration:.17g} {label}"[:375]
        raise ValueError("Unknown printer command")

    def math_command(self, operation, identity):
        """Prepare the normal LINK job, then bind and order the resulting board."""
        from dataclasses import asdict
        from hashlib import sha256
        from pathlib import Path
        import os
        import yaml

        from board_from_pcb import lay_out
        from chip_programmer import _check_request, bind_compiled_row, from_chip
        from workbench import math_chip, math_expansion

        if not identity.isascii() or not identity.isdecimal() or str(int(identity)) != identity or not 0 < int(identity) < 2**64:
            raise ValueError("Invalid Programmer job number")
        jobs = self.drive / "jobs"
        snapshot = jobs / f"{identity}.source.py"
        source = snapshot.read_text(encoding="utf-8")
        try:
            chip,request,values = math_chip(source)
        except SyntaxError as error:
            raise ValueError(f"Line {error.lineno}: {error.msg}") from error
        contract = from_chip(chip)
        _check_request(contract,{**request,"source_text":source})
        if operation == "prepare":
            base = Path(os.environ["NODUS_PROGRAMMER_TURING"]) / "extraction_contracts" / "program_extraction.yaml"
            extraction = yaml.safe_load(base.read_text(encoding="utf-8"))
            extraction["program_abi"] = {"records":{}, "bindings":[], "values":values}
            extraction_file = jobs / f"{identity}.contract.yaml"
            with extraction_file.open("x",encoding="utf-8") as stream:
                yaml.safe_dump(extraction,stream)
            with (jobs / f"{identity}.request.json").open("x",encoding="utf-8") as stream:
                json.dump({**request,"source_path":str(snapshot.resolve()),
                           "extraction_contract":str(extraction_file.resolve())},stream)
            return f"OK {chip.name} request ready"

        product = jobs / identity
        binding = bind_compiled_row(contract,request,product)
        revision = sha256(source.encode()).hexdigest()[:12]
        name = f"{chip.name}-{revision}"
        machine,interface = math_expansion(name,request,binding)
        if operation == "map":
            rows = [f"LLVM {binding['symbol']}     extents {binding['extent_dtype']}"]
            for column in request["columns"]:
                role,name = column["role"],column["name"]
                shape = "x".join(str(extent) for extent in column["shape"])
                slot = binding[role][name]
                contact = interface["connector"]["ports"][name]
                rows.append(f"{role.upper():6} {name:20} {column['dtype']} [{shape}] -> buffer {slot}   Edge {contact}")
            (product / "workbench.mapping.txt").write_text("\n".join(rows)+"\n",encoding="utf-8")
            return "OK LLVM buffers matched the board pins"
        if operation != "fabricate":
            raise ValueError("Unrecognized math chip operation")
        if identity in self.math_orders:
            return self.math_orders[identity]
        layout = lay_out(machine,name)
        job,stock = self.server.fabricate(layout)
        (product / "fabrication.json").write_text(json.dumps({"job":job.id,"machine":asdict(machine),
            "interface":interface,"program":binding,"receipt":"nodus-row-tool-product.receipt"},indent=2)+"\n",encoding="utf-8")
        result = f"OK {name} queued for etching and assembly" + (f". {'; '.join(stock)}" if stock else "")
        self.math_orders[identity] = result
        return result

    def console_command(self, line):
        from shlex import split

        command = split(line)
        if not command:
            return ""
        if command[0] not in {"help","clear","ls","df","machines","ping","route","jobs","stock","output","board","watch","wasm"}:
            raise ValueError("Use a Fabricator console command")
        if command == ["help"]:
            return "ls, df, machines, ping NAME, route NAME, jobs, stock, output, board, watch, wasm list, wasm export CHIP, clear"
        if command[0] in {"jobs","stock"} and len(command) > 1:
            raise ValueError("Use the Fabricator job controls to change orders and stock")
        if command[0] in {"ping","route"} and len(command) != 2:
            raise ValueError(f"Use {command[0]} MACHINE")
        return "\n".join(self.console.type(line))

    def programmer_stock(self, placement, operation, identity):
        from netplan import Unreachable

        if self.server.bus.stock.items["programmable-blank"].held not in placement["stock_locations"]:
            raise ValueError("The rack has no blank IC hopper")
        programmer = self.server.bus.programmer
        match operation:
            case "reserve":
                try:
                    self.server.net.request("server","programmer")
                except Unreachable as error:
                    raise RuntimeError(str(error)) from error
                if not self.server._up("programmer"):
                    raise RuntimeError("The chip programmer is powered off")
                programmer.reserve_target(int(identity))
                return "OK Blank IC seated"
            case "adopted" | "refused":
                programmer.settle_target(int(identity),operation == "adopted")
                return "OK Programmed IC used" if operation == "adopted" else "OK Blank IC returned"
        raise ValueError("Unrecognized programmer stock operation")

    def submit(self, machine):
        from workbench import put_panel_order
        from printed_parts import save_panel_notebook_meshes
        from sheet_metal_parts import panel_order_geometry

        self.sheet_order = self.sheet_plan = self.pcb_plan = self.harness_plan = ""
        machine, _, option = machine.strip().partition(" ")
        option = option.strip()
        if option not in {"", "nocase"}:
            raise ValueError("Use a saved machine name, optionally followed by nocase")
        order,_ = put_panel_order(self.drive,machine,self.manifests,nocase=option == "nocase")
        routes = next(record for record in self.manifests if record["machine"] == "server").get("rear_harness_routes",{})
        sheet_plan,pcb_plan,harness_plan = panel_order_geometry(order,routes)
        if sheet_plan:
            save_panel_notebook_meshes(self.drive,order,sheet_plan,machine)
        jobs = self.server.request(self.address,"PUT","/jobs/submit",{"board_order":order.name})
        self.sheet_order,self.sheet_plan,self.pcb_plan,self.harness_plan = order.name,sheet_plan,pcb_plan,harness_plan
        message = f"{len(jobs)} PCB jobs queued  {order.name[:12]}"
        return message + ("   Sheet programs ready" if sheet_plan else "   No case")

    def check_circuit(self):
        """Apply the bench's voltage step to the saved design using Electrofluid."""
        from math import isfinite
        from workbench import circuit_model, parse_circuit_draft, panel_orders_directory

        draft = panel_orders_directory(self.drive).parent / "circuit.pcb"
        design,rate,inputs,outputs = parse_circuit_draft(draft.read_text(encoding="utf-8"))
        board,sources,measure = circuit_model(design,rate=rate,inputs=inputs,outputs=outputs)
        sim = board.build_sim(rate)
        for source in sources.values():
            source.Vdc = 1.
        for _ in range(64):
            solution = sim.step()
        values = {name:sim.node_voltage(solution,net) for name,net in measure.items()}
        if not all(isfinite(value) for value in values.values()):
            raise ValueError("the bench could not measure finite output voltages")
        return "1 V step at sample 64   " + "   ".join(f"{name} {value:.6g} V" for name,value in values.items())

    def submit_circuit(self):
        """Compile and fabricate the circuit saved on this server's drive."""
        from hashlib import sha256

        from workbench import parse_circuit_draft, panel_orders_directory

        workbench = panel_orders_directory(self.drive).parent
        source = (workbench / "circuit.pcb").read_bytes()
        identity = sha256(source).hexdigest()
        if identity in self.circuit_orders:
            return self.circuit_orders[identity]
        design,rate,inputs,outputs = parse_circuit_draft(source.decode("utf-8"))
        destination = workbench / "circuits" / identity
        destination.mkdir(parents=True,exist_ok=True)
        (destination / "circuit.pcb").write_bytes(source)
        _,_,product = self.server.fabricate_circuit(design,destination,rate=rate,inputs=inputs,outputs=outputs,
                                                     receipt=destination / "result.json")
        result = f"{design.name} PCB queued  {product['fabrication_key'][:12]}   LLVM law ready"
        self.circuit_orders[identity] = result
        return result

    def advance(self, dt):
        from fab_chips import PERIOD_S

        self.elapsed += dt
        while self.elapsed >= PERIOD_S-1e-9:
            self.elapsed -= PERIOD_S
            if not any(job.state in ("queued","running","waiting") for job in self.server.spooler.jobs):
                self.elapsed = 0.
                break
            self.server.tick(PERIOD_S)
        count = len(self.server.bus.finished_outputs)
        if count != self.written_outputs:
            from workbench import panel_orders_directory

            manifest = panel_orders_directory(self.drive).parent / "fabricator-outputs.json"
            manifest.parent.mkdir(parents=True,exist_ok=True)
            for board in self.server.bus.finished_outputs.values():
                if board.fabrication_key:
                    preview = manifest.parent/"inventory"/(board.fabrication_key+".pim")
                    if not preview.is_file():
                        self.preview_board(board,preview)
            pending = manifest.with_suffix(".tmp")
            pending.write_text(json.dumps(self.server.bus.output_manifest(),indent=2)+"\n",encoding="utf-8")
            pending.replace(manifest)
            self.written_outputs = count
        return count

    def preview_board(self, board, destination):
        from engine_mesh import build_engine_mesh_instances
        from fab_process import workpiece_mesh
        from inventory_preview import preview_instances
        from light_table_parts import _machine

        layout = self.server.bus.layout_for(board)
        if layout is None:
            return
        model = _machine("inventory-board",board.name,"")
        model.parts.extend(workpiece_mesh(layout,board,"inventory-board",(0,0,0),(1,0,0),(0,0,-1)))
        graph = model.build_graph()
        nodes = {"node_"+node["identity"].replace("/","_").replace(".","_"):node for node in graph["nodes"]}
        preview_instances(build_engine_mesh_instances(graph),nodes,destination)

    def status(self):
        jobs = self.server.spooler.jobs
        running = next((job for job in jobs if job.state in ("running","waiting","queued")),None)
        if running:
            step = running.steps[running.at]
            unit = self.server.bus.procs().get(step.machine)
            holding = unit.holding if unit and hasattr(unit,"holding") else ""
            if holding:
                return f"{step.machine}: {holding}"
            return f"{running.name}  {step.machine}  {running.at}/{len(running.steps)}"
        failure = next((job for job in reversed(jobs) if job.state == "failed"),None)
        if failure:
            return f"{failure.name}: {', '.join(failure.log)}"
        return f"{len(self.server.bus.finished_outputs)} finished PCBs in Fabricator output"

    def next_output(self, after):
        bus = self.server.bus
        number = min((number for number in bus.finished_outputs if number > after),default=0)
        return number,bus.output_record(number,bus.finished_outputs[number]) if number else {}

    def collect_output(self, number, revision):
        return self.server.bus.collect_output(number,lambda board: board.fabrication_key == revision)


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
    "output                   completed workpieces still in the rack",
    "wait [turns]             run until the jobs finish",
    "jobs  submit <job>  cancel <id>",
    "watch                    the watchdog: heartbeats, resets",
    "chips                    python chips tried in the programmer",
    "wasm list | export CHIP  WebAssembly exports on the workbench drive",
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
        if cmd == "wasm":
            if args == ["list"]:
                return sorted(s.wasm_chips)
            if len(args) == 2 and args[0] == "export":
                product = s.export_wasm(args[1])
                return [f"WebAssembly ready: {product.relative_to(s.workbench_disk).as_posix()}"]
            raise ValueError("Use wasm list or wasm export CHIP")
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
            warn = s._board_stock(name,getattr(s.bus,"layouts",{}).get(name))
            job = s.spool_board(name)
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
            st.refill(args[0],int(args[1]))
            s.bus.assembler.refill()
            return [f"{args[0]}: {st.items[args[0]].count}"]
        if cmd == "output":
            pieces = getattr(s.bus,"finished_outputs",{})
            return [f"{number:3d}  {piece.name}  {len(piece.soldered)} parts soldered"
                    for number,piece in pieces.items()] or ["No finished workpieces awaiting pickup"]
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
def fab_job(store: Store, board: str, *, path=None):
    """A board's job from its files on the disk: vent and extract, expose, develop, etch, rinse and drain the
    board in the etcher, then place and solder each part in the pick-and-place file in the assembler."""
    base = path or f"/boards/{board}"
    pos = csv.DictReader(store.get(f"{base}/{board}-pos.csv").splitlines())
    out = [f"# {board}: from {base}", f"PUT etcher /job {base}", f"PUT assembler /job {base}",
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
    for row in pos:
        out += [f"# {row['Ref']} {row['Val']}", "PUT assembler /controls/pick 1", "WAIT assembler /indicators/pick_lamp 0",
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
