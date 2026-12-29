# NODUS + MACHINE SIM: NO MAGIC CODE, NO STATIC HARDCODING

Read this before changing a Nodus canvas, a Machine Sim object, a shell, or a service connection in SpeakToMe.

## What went wrong in True Blank

The owner asked for the real text adventure to start on an empty plane with a service cabinet, narrator, ordering terminal, and safe. The first purchase was supposed to use the existing ordering and delivery machinery. I treated that as a greenfield implementation. I wrote a new board with fixed narration, a one-item catalogue, and substitute accounting and delivery state. The resulting receipt demonstrated my substitute. It gave the owner no evidence that the existing narrator, stock catalogue, safe ledger, or delivery inventory had worked together.

I made the same mistake when asked to connect the instance to the shared graph. I changed the web server to insert published snapshots into the viewer response. The instance appeared on the page, but there was no native cable and no packet sample path. I reported visibility as completion before checking the actual connection. The web substitute was removed. The later native run used the same Nodus link and sample-sharing path as the Oscilloscope. The live graph showed both ends of the cable and returned samples from True Blank.

I wasted time building, launching, explaining, and replacing systems the project already had. That stopped the owner from using the result to do the next piece of work. I should have started with the working call paths and the commits that put them into service.

## Work from the installed machinery

- Start at a working example. Read the actual launch command, authored object, graph, and firmware. Follow the command from the user's input to the row or chip that owns the action and back to the output. Identify and reuse each existing boundary.
- Keep ownership with the world object that gives the behavior meaning. The map supplies places and objects. The narrator reads that state. The ordering equipment uses the real catalogue, safe ledger, and delivery inventory. A terminal displays the results it receives. Author facts such as an object's name, pose, and starting funds in the map or equipment that owns them.
- Build boards, chips, and controls with their actual interfaces. A chip sees the registers and pins its board provides. A relay reads its pins. An electrical part participates in the appropriate electrical solve. Logical signals use declared traces, buses, and ports. The power path, cable type, sockets, and edge all matter.
- Use Machine Sim's installed controls and sockets. Routes come from the authored objects. The shell sends input and presents output. A control photograph uses the real control map, and a patch makes a real Nodus edge through the existing cable system.
- Let Nodus schedule its graph. Rows send requests and read replies on later ticks. Driving the graph as a subroutine is forbidden. Follow the scheduler rule in [AGENTS.md](AGENTS.md).
- Connect and share through the native Nodus graph link when the task calls for a connection. Use graph and sample sharing on that link. Verify the remote instance, both cable endpoints, and a sample when the owner asks for live data. An HTTP view of graph readings is a publication, distinct from a native link.
- Verify through the user's real entry point. A purchase is proven by the catalogue order, the debit in the actual safe, and the parcel in the actual delivery inventory. A connection is proven by the live cable. If an existing entry point is genuinely missing or inaccessible, name the precise gap so the owner can decide how to extend that system.

## Starting points

- Native text adventure command and state binding. [Nodus text adventure](nodus/src/text_adventure.cpp)
- Stock catalogue, safe ledger, and delivery through the equipment's command path. [Stock](engine_toy/house_stock.py) · [Safe and ordering](engine_toy/office_store.py) · [Office service](engine_toy/server_os.py)
- Native graph link, graph sharing, and samples in a working launch. [Oscilloscope launcher](engine_toy/run-signal-cabinet.ps1) · [Meowdoku deployment](turing/examples/meowdoku/deploy/instances.json)
