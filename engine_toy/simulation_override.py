"""Object simulation cards use ordinary Nodus tensor ports and PCB card edges."""
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json

import pcb


@dataclass(frozen=True)
class TensorMessage:
    name: str
    dtype: str
    shape: tuple[int, ...]
    opcode: int | None = None


@dataclass(frozen=True)
class OverridePort:
    name: str
    direction: str
    messages: tuple[TensorMessage, ...]

    def pin(self):
        return pcb.Pin(self.name,self.direction,pcb.TENSOR_HANDLE)


@dataclass(frozen=True)
class SimulationOverride:
    """The object's tensor messages and the compatible implementations of its card."""

    identity: str
    ports: tuple[OverridePort, ...]
    local_row: str
    library_registrar: str | None = None
    connector_profile: str = ""

    def __post_init__(self):
        if len({port.name for port in self.ports}) != len(self.ports) or not self.ports:
            raise ValueError(f"{self.identity} must declare distinct card ports")
        if any(port.direction not in ("in","out") or not port.messages for port in self.ports):
            raise ValueError(f"{self.identity} ports need tensor messages and a direction")
        if self.connector_profile == "expansion-20" and any(
            sum(port.direction == direction for port in self.ports) > 8 for direction in ("in","out")
        ):
            raise ValueError("The 20-contact expansion edge has eight inputs and eight outputs")

    @property
    def contacts(self):
        # VCC, GND, and one logical tensor lane for each port. Edge footprints use pairs.
        if self.connector_profile == "expansion-20":
            return 20
        return 2 + len(self.ports) + len(self.ports)%2

    def contract(self):
        ports = {port.name:i for i,port in enumerate(self.ports,3)}
        if self.connector_profile == "expansion-20":
            ports = {port.name:i for direction,start in (("in",3),("out",11))
                     for i,port in enumerate((p for p in self.ports if p.direction == direction),start)}
        connector = {"kind":"card-edge","contacts":self.contacts,"fixed":{1:"+5V"},"ground":[2],"ports":ports}
        if self.connector_profile:
            connector["profile"] = self.connector_profile
        return {
            "schema":"machine-sim.simulation-override.v1",
            "identity":self.identity,
            "api":{"local_row":self.local_row,"library_registrar":self.library_registrar},
            "abi":{"transport":"Nodus AbstractTensor handle",
                   "ports":[asdict(port) for port in self.ports]},
            "connector":connector,
        }

    def negotiate(self, offered):
        """Accept an implementation with the socket's API and physical/tensor ABI."""
        expected = self.contract()
        keys = ("schema","identity","api","abi","connector")
        canonical = lambda record: json.dumps({key:record[key] for key in keys},sort_keys=True)
        if any(key not in offered for key in keys) or canonical(offered) != canonical(expected):
            raise ValueError(f"The offered card does not implement the {self.identity} socket contract")
        return sha256(canonical(expected).encode()).hexdigest()

    def connect(self, machine, board_name, name, bindings, *, library_row=None):
        """Mate a card to existing chip pins. Library rows are supplied by their owning session."""
        row = self.local_row
        execution = "local"
        if library_row is not None:
            if not library_row or not self.library_registrar:
                raise ValueError(f"{self.identity} has no registered library implementation")
            row,execution = library_row,"tensor_state_library"
        mother, = (board for board in machine.boards if board.name==board_name)
        if name in machine.chips() or any(board.name==name for board in machine.boards):
            raise ValueError(f"{machine.name} already has a board or chip named {name}")
        if set(bindings) != {port.name for port in self.ports}:
            raise ValueError(f"{self.identity} needs every declared port bound to a host pin")
        host_chips = {chip.name:chip for chip in mother.chips}
        pins = tuple(port.pin() for port in self.ports)
        traces,carriers = [],{}
        contract = self.contract()
        connector = contract["connector"]
        for pin in pins:
            host_ref = bindings[pin.name]
            chip,field = pcb._split(host_ref)
            host_pin = host_chips[chip].pin(field)
            if host_pin.signal != pin.signal:
                raise ValueError(f"{host_ref} does not carry the {self.identity} tensor ABI")
            card_ref = f"{name}.{pin.name}"
            if pin.direction=="in" and host_pin.direction in ("out","state"):
                writer,reader = host_ref,card_ref
            elif pin.direction=="out" and host_pin.direction in ("in","state"):
                writer,reader = card_ref,host_ref
            else:
                raise ValueError(f"{host_ref} and {card_ref} have incompatible directions")
            traces.append(pcb.Trace(writer,(reader,)))
            carriers[writer] = connector["ports"][pin.name]
        chip = pcb.Chip(name,"nodus",pins,source=row,settings={
            "simulation_override":contract,"execution":execution})
        board = pcb.Board(name,[chip],traces)
        edge = pcb.Ribbon(name,board_name,name,connector["contacts"],carries=carriers,
                          ground=tuple(connector["ground"]),fixed=connector["fixed"],kind=connector["kind"])
        fitted = replace(machine,boards=[*machine.boards,board],ribbons=[*machine.ribbons,edge])
        pcb.plan(pcb.Bench([fitted],[]))
        return fitted
