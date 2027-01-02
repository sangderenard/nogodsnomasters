"""Stylized, fictional game props for the garage inventory and reload station."""

from house_parts import assembled
from light_table_parts import _machine, _port
from light_table_scene import Placement
from room_parts import _box
from print_labels import decal
from dataclasses import asdict


# Game tool modes, matching the existing ballistic test gun catalogue.
MODES = (("9mm", "cable-band-blue"), (".45 acp", "cable-band-orange"),
         (".357 mag", "cable-band-green"))


def pistol_prop(mode, finish):
    identity = "game-pistol-" + mode.replace(".", "").replace(" ", "-")
    model = _machine(identity, f"{mode} single-shot pistol", "Stylized game pickup.")
    grip = _box(identity+".grip", (-.043, 0., -.025), (.043, .12, .025), finish,
                portable_label=f"{mode} single-shot pistol", interaction_tool="ballistic-gun",
                game_item={"kind":"pistol", "mode":mode, "loaded":True})
    _port(grip,"rest","machine-support",(0,0,0),(0,-1,0),.02,mating=False,role="portable-rest")
    model.parts.extend((grip,
        _box(identity+".body",(-.055,.105,-.045),(.055,.155,.115),"black-nylon"),
        _box(identity+".accent",(-.04,.15,.015),(.04,.17,.105),finish),
    ))
    return model


def component_token(kind, mode, finish):
    identity="game-token-"+kind+"-"+mode.replace(".","").replace(" ","-")
    label=f"{mode} {kind} token" if mode else f"{kind} token"
    model=_machine(identity,label,"Game inventory component.")
    token=_box(identity+".body",(-.027,0,-.025),(.027,.045,.025),finish,
               portable_label=label,game_item={"kind":kind,"mode":mode,"loaded":False})
    _port(token,"rest","machine-support",(0,0,0),(0,-1,0),.025,mating=False,role="portable-rest")
    model.parts.append(token)
    return model


def reloader_station(boards=None, rounds=1):
    """The bench, the pistols on it and what reloads them. `boards`: those of the projectile controller that run where it stands (all, in the
    house). `rounds`: how many of what every calibre needs."""
    machine=_machine("game-reloader","Game reload station","Fictional inventory workbench.")
    machine.parts.extend((
        _box("game-reloader.bench",(-.38,.0,-.22),(.38,.86,.22),"blackened_steel"),
        _box("game-reloader.top",(-.42,.86,-.24),(.42,.91,.24),"studio-oak"),
        _box("game-reloader.press",(.14,.91,-.16),(.36,1.26,.12),"cable-band-blue",game_station="reload-press"),
        _box("game-reloader.filler",(-.36,.91,-.16),(-.18,1.20,.03),"black-nylon",game_station="reload-filler"),
        _box("game-reloader.panel",(.17,1.01,.125),(.33,1.07,.15),"white-enamel",
             role="control-button",control_label="Reload",game_control="reload"),
        _box("game-reloader.case-tray",(-.36,.91,.045),(.36,.935,.125),"black-nylon",game_bin="cases"),
        _box("game-reloader.slug-tray",(-.36,.91,-.047),(.36,.935,.031),"black-nylon",game_bin="slugs"),
        _box("game-reloader.primer-tray",(-.16,.91,-.19),(.08,.935,-.115),"black-nylon",game_bin="components"),
        decal("game-reloader.label","RELOAD",(.25,1.04,.151),(1,0,0),(0,0,1),.022,ink="pad-white"),
    ))
    # The actual existing projectile controller's five board designs occupy
    # individual shelves inside the station, with their declared native chips.
    import pcb
    from projectile_machine import controller_machine
    controller=controller_machine(4)
    for index, card in enumerate(b for b in controller.boards if boards is None or b.name in boards):
        chips={chip.name for chip in card.chips}
        contacts=[connector for connector in controller.connectors
                  if connector.pin.split(".",1)[0] in chips]
        design=pcb.Machine("projectile-"+card.name,[card],contacts,klass=controller.klass)
        y=.12+.085*index
        machine.parts.append(_box(f"game-reloader.projectile-{card.name}",(-.27,y,-.16),(.27,y+.005,.16),
                                  "fr4-laminate",role="circuit-board",pcb_machine=asdict(design),
                                  projectile_board={"kind":card.name,"batch":4}))
    placements=[Placement("station",machine,(0,0,0))]
    for i,(mode,finish) in enumerate(MODES):
        x=-.27+.25*i
        placements.append(Placement(f"pistol-{i}",pistol_prop(mode,finish),(x,.91,.18)))
        placements.append(Placement(f"case-{i}",component_token("case",mode,finish),(x,.935,.085)))
        placements.append(Placement(f"slug-{i}",component_token("slug",mode,finish),(x,.935,-.01)))
    for k in range(rounds):
        more=f"-{k+1}" if k else ""
        placements.append(Placement("primer"+more,component_token("primer","","white-enamel"),(-.1+.06*(k%2)*(rounds>1),.935+.046*(k//2),-.15)))
        placements.append(Placement("filler-token"+more,component_token("filler","","black-nylon"),(.02+.06*(k%2)*(rounds>1),.935+.046*(k//2),-.15)))
    return assembled("game-reloader-bench","Garage reload station",placements)
