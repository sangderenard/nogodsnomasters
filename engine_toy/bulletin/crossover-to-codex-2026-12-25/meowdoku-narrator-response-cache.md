# Meowdoku narrator response cache

Recorded 2026-12-28. Each instance offers its own text adventure interface. It can also opt into Meowdoku for generating and reusing narration. The instance keeps authority over movement, object actions, inventory, and player state.

- After a narrator reply, `vote 0` through `vote 5` rates that reply out of five stars. Meowdoku stores the response and the player's vote in its SQL database, keyed by response and player identity so the same player can revise a vote without counting twice.
- Cache lookup requires a full match on the narration inputs, including map and object revisions, the command, room and poses, viewer permissions, and the player's knowledge. The instance still resolves line of sight and rolls Notice or careful examination for each turn. A cached reply is eligible only when its disclosed observations pass the current turn's visibility, roll, and memory checks.
- Select among eligible replies with a configurable temperature that favors higher-rated responses while leaving room for alternatives. A cache miss can ask for a fresh reply. Reusing a reply never repeats a gameplay action or replays another player's random roll.
