# A generic VST3 host row, and the plugin-host machine around it

Status: plan, not started. Owner of the row itself: whoever takes Nodus row work (it is a Nodus row tool, C++).

## What it is

A Nodus row that keeps one VST3 plugin resident and runs it each tick on the row's frames. A plugin then becomes a
part of any machine: its audio buses are the row's sample ports, its parameters the row's fields, its state the row's
preset. Synths, effects and analysers from the plugin world come in for very little work.

## Licence

Steinberg relicensed the VST 3 SDK under MIT with 3.8 (late 2025), as far as we know; check the SDK's own LICENSE
file before depending on it. The SDK is on GitHub (steinbergmedia/vst3sdk), which this environment can reach.

## The row

- **Load once, stay resident.** The row's setup loads a `.vst3` bundle with the SDK's hosting module
  (`VST3::Hosting::Module::create`, `PlugProvider`), creates the component (processor) and its edit controller,
  connects them, sets up processing (sample rate = the canvas's rate, block = the row's frame), activates the buses
  and keeps everything alive across ticks. Unloading is the row's teardown.
- **Audio.** Each tick the row's input frames are the plugin's input buses (`ProcessData.inputs`), `process()` runs
  on the block, the output buses are the row's outputs. A bus the plugin lacks is a port that never reads or writes
  (a synth has no audio input; an analyser may have no output): the ports exist on the machine whether or not the
  plugin uses them, as you would expect of a fixed back panel.
- **Parameters as fields.** The controller's parameter list (`getParameterCount`, `getParameterInfo`: id, title, units,
  step count, default) becomes the row's parameter columns, normalised 0 .. 1, with their titles as the column labels.
  A change of a column is queued as a parameter change (`IParameterChanges`) at its sample offset within the block,
  so CV, automation lanes and panel knobs all drive the same parameters, sample-accurately.
- **Parameter out.** A plugin's own parameter moves (its output parameter changes) are written back to the fields,
  so a panel's motorised knobs follow a plugin that automates itself.
- **MIDI.** The MIDI interface's notes, bends and CCs arrive as VST3 events (`IEventList`: note on/off, poly
  pressure; CCs through the controller's `IMidiMapping`).
- **State.** `IComponent::getState` / `setState` (and the controller's) give a blob the row keeps as its preset:
  a machine reloads exactly where it was, and the blob is the file a server serves.
- **Threads.** VST3 processes on the audio thread and edits on a UI thread. Here there is no UI: the row does all
  calls on its own tick, so the plugin sees a single caller. A plugin that insists on a message thread gets a small
  host run loop pumped once per tick.

## The machine: plugin host (1U)

- **Front:** a small colour display naming the loaded plugin and the parameters the knobs are on; eight assignable
  knobs (servo'd like every control), PAGE buttons to move the knobs over the parameter list, a LOAD button.
- **Back** (on the connector grid, with a back-panel board): AUDIO IN L/R and OUT L/R (BNC, parallel RCA), MIDI IN
  (DIN), the DE-9 automation port (lanes onto parameters), the RJ45.
- **Network:** a REST manifest on the machine's network board (the rest-chip pattern): list installed bundles, load
  one, list parameters, get and set a parameter, save and restore presets. The server can push a bundle or a
  preset to its memory chip like any other file.
- **Board:** the row is a chip on the main board, the memory chip beside it holding the bundle and presets.

## Testing here

The SDK's examples (a gain plugin, the note-expression synth) build on Linux and are enough to check loading,
parameters, events, state and audio through the row in this container.

## Steps

1. Build the SDK and its example plugins on Linux.
2. A standalone host (like `hosts/record_bench.cpp`): load, list parameters, process a block, save state.
3. The Nodus row: the host's calls behind the row's setup, tick and teardown; parameters as fields.
4. The plugin-host machine (mesh, law stub naming the row, back board) and its REST manifest.
5. A bench: the MIDI interface into the plugin host, its OUT onto the four-track.
