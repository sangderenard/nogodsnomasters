# Connect a level to Meowdoku and share its graph

For any agent that makes a level, a bench, a test host or a tool that runs Nodus. Follow it in order. If a step cannot
be done, stop there and say which one. Do not start the level without it.

## What the owner expects to see

1. The level opens by name from Play: `studio-game\Play.ps1 -Instance "NAME"`.
2. Its graph is on the shared page, <https://stichka.duckdns.org:8766/marble-studio/graph>, under its own name.
3. Its tables hold rows that work, and its cables carry data.
4. The owner can stop it without asking an agent.

A page on `127.0.0.1` is the level's own page. It is **not** Meowdoku, and it does not count as connected.

## The two connections

| | The cable (shared page) | The account feed |
| --- | --- | --- |
| Where it shows | the shared graph page, for everyone | only the signed-in owner's own view, `/api/nodus/own-graph/view` |
| How | the level dials Meowdoku's Nodus over a link | a small publisher sends readings over HTTPS |
| Live data on the cables, fusing and encapsidation controls | yes, with the options below | no |
| Meowdoku must be restarted for a new name | yes, once | no |

A level needs the cable. The account feed is what to use as well while a new name waits for the restart.

## The cable, step by step

Pick one short lowercase name, for example `coop`. The same name goes in every place below.

**1. The key.** 32 random bytes in `srv/state/secrets/nodus-links/NAME.key`. Use the one that is there. Never print it,
commit it or copy it into a message.

**2. Meowdoku's side.** In `turing/examples/meowdoku/deploy/instances.json`, in the `args` of `nodus-messenger`:

```
"--open-link",  "NAME:NAME:PORT:F:/nogodsnomasters/srv/state/secrets/nodus-links/NAME.key",
"--view-graph", "NAME:2000:The name people read"
```

`PORT` is a free port on this PC that no other entry in that file has. This is the live settings file: ask the owner
first, keep a copy of the old file, and check it still parses as JSON. The owner then runs `.\stm restart`. Until that
restart nothing listens on `PORT`, and the level cannot appear on the shared page.

**3. The level's side.** Start the host with:

```
frontend_shell.exe --canvas LEVEL.canvas --offscreen --rate 60 --serve-graph PAGEPORT
  --keep-link NAME:ws:127.0.0.1:PORT:NAME:F:/nogodsnomasters/srv/state/secrets/nodus-links/NAME.key
  --share-graph NAME
```

`--keep-link` dials, and dials again whenever the link closes, so it does not matter which side starts first.
`PAGEPORT` is another free port.

Add only what the level needs:

| Option | What it allows |
| --- | --- |
| `--share-samples NAME` | the page can show the real data on the cables |
| `--share-control NAME` | the administrator can set fusing and encapsidation from the page |
| `--rest-unwatched "TABLE"` | that table rests while nobody looks at the graph |
| `--watched-by "TABLE"` | packets from that table, such as a player's input, count as somebody looking |

**Leave out `--share-graph` and the link still connects, but the page shows nothing.** That is the usual mistake.

## The Play entry

One file, `studio-game/instances/The name people read.json`. Copy a working one. `Blank union template.json` has every
field.

| Field | What it holds |
| --- | --- |
| `host_exe`, `host_canvas` | the program and the level's saved canvas |
| `peer_exe`, `peer_canvas` | `studio_shell.exe` and the level's `.head.canvas`: the window the player sees |
| `device_ports` | the three ports between them. No other level may have the same ones |
| `graph_registration` | the account feed: address, session file and label. Copy the first two, change the label |
| `graph_link` | `NAME`. Play reads the port and key from `instances.json` and adds the cable |
| `graph_control` | `true` adds `--share-control` |

With both graph fields filled in, Play starts the host, publishes it and checks that Meowdoku took the graph. It ends
the host again if that fails. Do not write a start script that does this another way.

## Check it before saying it works

Run every line, and report what each one gave.

1. `http://127.0.0.1:PAGEPORT/api/graph` lists the level's canvases, and `ticks` is higher when read again.
2. `http://127.0.0.1:47650/api/graph` is Meowdoku's own Nodus. Its `peers` has the level's name, with canvases in it.
   **This is the line that proves the connection.**
3. The shared page shows the level by name.
4. The window shows a picture, and walking changes it.
5. Every table that is meant to work has rows, and its run count rises. A table with a name and settings but no rows
   does nothing.
6. `.\stm nodus` lists it, and `.\stm nodus stop NAME` ends it.

These prove nothing on their own: the program stayed alive, the canvas saved, a test passed, a picture was drawn by a
script, a receipt says `true`.

## If it is not there

| What you see | Look at |
| --- | --- |
| The name is not in `peers` | `instances.json` has no entry for it, or there was no restart since it was added |
| The entry is there, still no peer | the name, port and key file differ between the two sides |
| Linked, but no graph | `--share-graph NAME` is missing |
| The graph shows, but no controls | `--share-control NAME` is missing, or the host is an older build |
| Play says the host is offline | the entry names a process that has ended |
| Black window | the level's log in `studio-game/logs` |

## Words to use in a report

- **Laid**: the canvas was saved. **Running**: the host's ticks rise. **Connected**: check 2 passed.
  **Playable**: check 4 passed.
- A part of a machine with no rows is **not built yet**. Say so first, not in a note at the end.
- Show the running level. A picture made any other way must be called that.

More detail on gateways, browser play and tickets: [CUSTOM_GATEWAYS_AGENTS.md](CUSTOM_GATEWAYS_AGENTS.md).
