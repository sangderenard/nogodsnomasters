# Avatar playback, broadcasting and learning (2026-12-21)

The house map remains the owner of occupants and their room membership. Its
existing `MapOrder::occupant` accepts an identity, room and feet. `WalkActor`
already separates an actor's motion from the shared `WalkWorld`, and the
Resident's existing walk path uses `WalkWorld::apply(actor, command)`.

## Playback and time

- Give the recording pather its own named bake avatar and camera. A completed
  VCR take publishes an asset receipt. It must never move a human player.
- A human playing a take occupies the pose of the frame actually presented.
  Carry the actor identity, take ticket, frame ordinal, look direction and
  playback action through the game's native FIFO. The game machine resolves
  the frame against the trusted recording's camera metadata, resolves room
  membership through the existing map and publishes the occupant's position.
  The displayed frame and the shot origin must have the same pose.
- Pause holds the player's pose and time. Resume starts from that frame.
  Cache hits use the same recorded poses and room transitions as new takes.
  Rewind uses the existing managed-time save/restore machinery when the game
  machine is in turn mode. Free play continues on its native time policy.
- A completed turn may be replayed or skipped without running its actions a
  second time. Have the game machine own phase, energy, provisional actions,
  commitment, and the committed result. Multiple players use distinct actors.
- The game engine is the existing Game I/O console in the Resident rack,
  with its four front controller sockets and memory-card bays. Eight further
  controller connections can be occupied by NN carriers. The source's socket
  determines its actor identity. The local keyboard/controller, remote player
  and NN must use the same actor control and action connections. The console
  selects free or turn-based operation, randomizes the connected actors at
  each energy span, reserves provisional energy and permits only that actor's
  controls during its turn. Accept commits the span's cost. Undo returns
  energy after the managed state owners confirm restoration.
- The console supplies the office wall clock's existing `HouseClockOrder`
  input. In turn mode, the existing reference order holds world time while
  the console has no authorized action, and advances it by the permitted
  interval. Free mode releases the reference. The clock's normal room and
  board output wires continue to distribute time within the map. Memory-card
  save/restore must include the managed clock and affected world parameters
  before undo is reported successful.
- The browser supplies commands and presents the frames it receives. Its
  existing frame callback associates the displayed image with the actual
  VCR camera pose. Native per-player playback ownership remains to be wired.

## Communications in the woodshop

Follow the three-device plan in `woodshop-broadcast.md`. The radio mast serves
the in-game wireless broadcast. The A/V dish carries the SDL and video
streams. The data dish connects the Ethernet gateway to the existing network
rows. Geometry keyframes and deltas are a reliable ordered stream with a
sequence and base keyframe. A receiver joining the game begins from a
keyframe and then consumes the subsequent deltas. Player actions, impacts and
turn commitments also require reliable ordered delivery. Datagram player
pose announcements can be sequenced and latest-only; browsers use the
WebSocket bridge. Transport does not decide simulation outcomes.

## Five learning avatars

Use the authored learning rack (`learning_rack.py`): its removable forward,
reverse, loss and Adam cards and existing certified `learning_chips.py`
compiler. `avatar_learning.py` supplies a trainable action-value network with
normalized observations of candidate pather actions, health, motion, energy,
observed threats, cover and visit history. Candidate actions are legal native
controls; the NN supplies preferences and the native pather and collision
world execute them. Give each avatar its own weights and optimizer state,
identity, observations and route requests. The game machine measures survival
in simulation seconds, prepares discounted survival targets for the action
actually taken and batches experience for the existing training carrier.
Training and optional evolution run on deferred ticks with fixed work budgets.
Exploration and respawn belong to the native game policy. An avatar's recorded
view can populate the durable cache for other players.

The existing N-key door signage starts hidden in live mode. For static
panoramas the pather's sign data needs its own projection layer, through the
same world-to-camera transform, so that hiding or revealing it never requires
another bake.

The web viewer is Canvas 2D CPU projection using the original lens laws.
Projected portal markers refer to native PATHER decisions and their authored
thresholds. Control surfaces and arbitrary new location requests need native
ray-hit receipts with object/surface identity, exact coordinates and normal;
the native pather should then solve the requested approach through its normal
collision and portal paths.

The garage's fictional combat station will use the existing inventory to hold
single-shot props, empty weapons and matching game component items. Reloading
is an inventory transaction owned by the station. Confirmed shot/hit receipts
feed the console's combat rewards, and the avatar mesh carries configurable
game hit-zone identities. The training target combines simulated survival
time, credited hits and received-hit penalties, using the existing learning
carrier for the update.

The physical dishes, multiplayer playback state machine, learning-machine
installation and training experience plumbing are outstanding until their
native entries and FIFO contracts have been installed and tested.

## Verified source work in this session

- Native playback presentation accepts the actual recording ticket, frame
  ordinal and view direction, with the exact arrival panorama represented by
  a reserved ordinal. A native reader resolves the camera and arrival
  sidecars and sends the occupant's feet to the House Map. Focused row tests
  and both raw and FFmpeg VCR sidecar tests passed in the isolated worktree.
- The combined woodshop/playback source patch passes apply checks against the
  active Nodus tree. The native data dish's keyframe, sparse delta, sequence
  gap and periodic keyframe tests passed. The patch has not yet been laid.
- The survival value chip passed eager/SSA shape checks and compiled native
  forward, reverse and MSE loss products. Its combined training motion hit
  a Turing `ssa_call_shape_evidence` revision refusal. The compiler repair
  is being verified in its own worktree.
- The browser now associates presentation acknowledgements with the actual
  painted recording frame, or the exact arrival panorama. Its authenticated
  REST FIFO transport passed the focused delivery test.
- Native projectile trajectory, terminal impact, tumble and projected area
  laws passed batch widths one and four against the symbolic references.
  The trigger/batch adapters and the shared posed-triangle collision input
  passed their focused tests; the complete collision/damage graph is pending.

## HAL model service

Meowdoku's hosted Llama is an explicit manual service. Remove it from the
Apache supervisor's automatic tasks and from normal stack start/restart.
The isolated Windows task is registered disabled; the operator can still
explicitly enable it with `stm llama` during the transition.

HAL should own the local model selection, load/unload and power controls.
Use the existing llama.cpp executable and the existing Hermes local-provider
configuration (`hermes_agent.py`), which already accepts an arbitrary model
file and aliases the local inference endpoint. A powered HAL machine issues
model lifecycle requests through the existing Nodus system/exec boundary;
readiness, load errors and inference replies return through its FIFO ports.
Hermes uses the selected local model and the avatar's own identity, and
publishes permitted decisions to the same native game controls. Do not
auto-start another Meowdoku-hosted model or add a game simulation to the
process gateway. HAL's model service and native control wiring are pending.
