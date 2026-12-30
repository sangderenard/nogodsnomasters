# `C:\dev\Powershell` — top-level workspace map

## Nodus and Machine Sim

Read [NODUS + MACHINE SIM: NO MAGIC CODE, NO STATIC HARDCODING](NODUS_MACHINE_SIM_NO_MAGIC_CODE.md)
before changing Nodus, Machine Sim, a shell, or a service connection. Reuse the installed
machines, state, and graph contracts, and verify them through the real entry point.

## Levels

Read [How levels work](HOW_LEVELS_WORK.md) before making, changing or reporting on a level. A level
starts with Play, every machine in it runs on its graph, and it has been played before it is
called done.

## Instance launch and Meowdoku graph visibility

Before launching any interactive or headless Nodus instance, configure its
authorized Meowdoku graph connection. This applies to isolated lays, tuning
clones, test hosts, and their shells. Check the graph endpoint and the existing
session or link configuration before launch. Keep credentials in the existing
credential files. If the authorized connection is unavailable, stop before
launch and report the missing configuration.

Follow [Connect a level to Meowdoku](CONNECT_TO_MEOWDOKU.md) step by step, and run
its checks before saying a level works.

Read [Custom gateways](CUSTOM_GATEWAYS_AGENTS.md) before making a gateway or
requesting a graph channel. It traces the existing native, browser Play, and
HTTP publication paths from configuration through verification and cleanup.

## Graph tuner deprecated

The graph tuner is deprecated (owner, 2026-12-29). Do not run it. Keep it out
of default instance startup and preserve the manual launchers and trial
records for diagnosis.

## ⛔ THE WORST THING CODE CAN DO HERE: DRIVE THE GRAPH AS A SUBROUTINE

**Never call `nodus_headless_step`, `nodus_headless_run_to_quiescence`, or any
other "advance the graph" call to get an answer back inside your own function.**

That is not scheduling. It runs the entire graph (every table, at every
depth, with a slice of step time handed to all of it) as a subroutine of one
caller, and blocks until it finishes, often in a loop "until the reply shows
up". It advances the world by extra ticks nobody scheduled. It lets a row
re-enter the graph that is running it. It has been found doing this in the
camera, the Phong worker, light controls, sheet motion, execution-mode
changes and more (`Turing/docs/AUDIT_SHELL_ENVELOPE_2026-12-16.md`).

The rule:
- **Nodus is never driven by its content.** Rows, tables, canvases, racks and
  boards never step any graph. A canvas row passing the tick it was given to
  the canvas it holds is the only nesting step, and it is the graph's own.
- **The shell is a shell.** It puts input on ports, takes output off ports,
  and presents frames. It does no simulation and never waits on the graph.
- **Request now, read later.** Publish the request on a port or edge and
  return. The reply arrives on the graph's own ticks; read it then. Until it
  arrives, show the last good state.
- A "loop until the reply arrives" around a step call is a defect to delete on
  sight, not a pattern to copy. Guard: `NODUS_STEP_GUARD=1` logs in-row steps,
  `=2` aborts.


Compiler handoff (2026-10-11): canonical Turing is the independent repository
at C:/dev/Powershell/turing. Compiler repairs and profiling are integrated there;
read turing/TEST_BASELINE_AND_HAZARDS.md's current opening receipt. The
native-fallback-link parent worktree contains only an ignored copied Turing
child; merging this outer repository will not transfer ignored compiler source.

## Project identity: one history, separate repositories

**This workspace is the historical and architectural document of the SpeakToMe
project.** The owner's 2026-11-11 UTC clarification supersedes the old description
of an unrelated "junk drawer" with no shared purpose. SpeakToMe is the originating
application; many engines and subsystems developed here are both independent
engineering projects and machinery needed to realize it. Demonstrations show
those systems, not a replacement purpose for the whole project.

Do not turn that shared purpose into a claim that every directory is one Git
repository, every interface is implemented, or every piece of source has a proven
common ancestor. Read these layers before making that judgment:

- [README.md](README.md): purpose, current routing, ownership and limits.
- [SPEAKTOME_PROJECT_ATLAS.md](SPEAKTOME_PROJECT_ATLAS.md): systems, contracts,
  repository/worktree classification and licensing boundaries.
- [SPEAKTOME_HISTORY.md](SPEAKTOME_HISTORY.md): dated history and project intent.
- [SPEAKTOME_FORENSICS.md](SPEAKTOME_FORENSICS.md): evidence grades, claim register,
  reproducible investigation, exclusions and continuation queue.
- [SPEAKTOME_REPOSITORIES.json](SPEAKTOME_REPOSITORIES.json) and
  [SPEAKTOME_COMMIT_TIMELINE.csv](SPEAKTOME_COMMIT_TIMELINE.csv): pinned initial
  evidence, not a live status monitor.

Treat source transfers, implemented boundaries, conceptual continuity, and the
owner's intentions as different kinds of evidence. Retain dates and hashes when
quoting old success/failure receipts. A source-emission pass is not a successful
binary, and a working isolated demonstration is not proof of an integrated
SpeakToMe product. Do not erase unsuccessful experiments: they explain why the
current systems have their shape.

## Git status of this directory

This folder is the outer integration and coordination repository, whose default
branch is `nogodsnomasters` (verify the active worktree separately), with `origin` at
`https://github.com/sangderenard/nogodsnomasters.git`. The repository tracks
coordination files located directly at this level and a few deliberate,
narrowly whitelisted child projects (`site/`, `engine_toy/`,
`string_core/`, and `creature_builds/`). `.gitignore` treats every other child directory as opaque.
The separate Electrofluid repository and remote belong to `pcb/`.

Do not force-add ignored directories or broaden the child-directory ignore
rule. A new tracked child must be named explicitly beside the existing
exceptions. All other child projects retain their own Git histories and
local-only files; this repository documents how they relate but does not own
or back up their contents.

## Build products and scratch: put them where they belong, clean up after yourself

On 2026-12-22 the C: drive was down to 2.9 GB free, and about 11 GB of
leftovers from a single day of agent work had to be deleted by hand. The same
leftovers keep coming back, so:

- **One saved house per refresh is not a history.** Every
  `nodus_house_load --plugin-source=... --save=<new>.canvas` writes about
  90 MB plus a `.modules` folder under `studio-game/actor-house/`. Lay
  checkpoints (`*.canvas.checkpoints`) are 350–460 MB each. Once a newer
  house is running and verified, keep the running one and **one** rollback,
  and ask the owner to remove the rest. Do not name throwaway refreshes as if
  they were releases.
- **Superseded packages** (`studio-game/lit-*-house/`) are 0.5–1 GB each.
  The running canvas names exactly one package; check which with
  `grep -ao 'studio-game/[a-z-]*-house/game'` on it. Archive takes keep their
  own hard-linked copies under `actor-house/geometry-log/packages`.
- **Logs go in `studio-game/logs` or your scratch folder**, never the repo
  root. `nodus/` currently has about 60 stray `build_*.log`,
  `build-bridging-*.log` and `build-*.out` files at its top level, and about
  ten one-off `build-*` trees. Use the existing `build`/`build-next` trees;
  do not create a new build directory per experiment.
- **Generated bindings are build output.** Do not leave `*_cpython.cpp` /
  `*.pyabi` files in `nodus/module_library/source/tools/` (19 are there now,
  untracked). They are regenerated on lay and point at absolute local paths.
- **`nodus/module_library/bin`** holds every hashed row build (5,000+ files,
  up to 61 versions of one row). Saved canvases load through their own
  `.modules` folder; old hashes in `bin` can go together with the canvases
  that used them, not before.
- **Workspace root**: `_desktop_*_temp.py`, `*.stackdump`, `*.obj` probes and
  similar scratch belong in your session scratchpad.
- **Traversal recordings roll on their own** since Nodus `8ec2435`: the
  geometry log keeps at most 2 GiB in 256 MiB segments and the VCR keeps at
  most 1 GiB of finished takes. Do not add another cleanup mechanism for them.
- **Before deleting anything, read the start command of the running host and
  gateway.** They can name files you would not expect: the gateway's
  `--token-file` was inside the old `ordered-house/` recordings folder and was
  lost with it on 2026-12-22. Keep credentials outside data folders.
- Deleting needs the owner's OK. Bring them a list with sizes and what still
  references each item.

## Where agent behavior guidance actually lives

This file is a map, not a style guide. If you're an agent looking for rules
on how to behave, test, install dependencies, or navigate this tree, **go to
[`speaktome/AGENTS.md`](speaktome/AGENTS.md)** and its companions:
- [`speaktome/AGENTS_FILESYSTEM_MAP.md`](speaktome/AGENTS_FILESYSTEM_MAP.md)
- [`speaktome/AGENTS_TESTING_ADVICE.md`](speaktome/AGENTS_TESTING_ADVICE.md)
- [`speaktome/AGENTS_DO_NOT_PIP_MANUALLY.md`](speaktome/AGENTS_DO_NOT_PIP_MANUALLY.md)

A few other subfolders (`amp/`, `ampgit/`, `geometry/`, `turing/`, `codex/`,
`codex-personal/`) also carry their own `AGENTS.md` — when working inside
one of those, its local file governs that folder, not this one.

Before starting nontrivial work anywhere in this tree, check
[`speaktome/AGENTS/experience_reports/`](speaktome/AGENTS/experience_reports/)
for prior agents' reports. It's `speaktome`'s own guest book, but past
agents have used it to record findings, decisions, and prompt history for
work that touched other subfolders too (`turing/`, `nodus/`, cross-project
handoffs) — it's the closest thing this workspace has to a shared memory
across the independently versioned workspace. Skim it for anything relevant to the folder you're
about to work in, then defer to that folder's own `AGENTS.md` for the local
rules that actually govern it.

## Subfolder / root-file profile

| Path | What it is |
|---|---|
| `.claude/` | Claude Code local settings for this directory. |
| `.git/` | Git metadata for this folder's repo (see remote note above). |
| `NODUS_PLUCK_HANDOFF.md` | Cross-project coordination doc for the active `nodus` ↔ `spectral-analyzer` integration effort — one of the historical contracts connecting component repositories. |
| `NODUS_TENSOR_CORE_EXTRACTION_HANDOFF.md` | Resolved `nodus_tensor_core` substrate-extraction record (2026-07-25, green update 2026-07-26). The historical linker failure is retained for archaeology; its opening status block describes the current tensor/calculator boundary. |
| `research/` | Cross-repo research library on abstract-tensor→any-language translation (turing ↔ nodus), the tensor-subsystem substrate, and the UI-as-structure architecture rationale. Start at `research/README.md`. |
| `_quarantine/` | Noise, orphaned archives, third-party tool checkouts, and superseded duplicates moved out of the way (2026-07-25). Not part of the ecosystem — see the section below. The historical classification below is not a current deletion authorization; verify uniqueness and dependencies before proposing changes. |
| `amp/` | Python/C audio graph runtime ("AudioGraph" control-history driven). Has its own `AGENTS.md` with a strict no-ad-hoc-smoke-test policy. |
| `creature_builds/` | Every build of the mechanical creature game: `<page>/<vNN-label-sha8>/` holds every file a build loads, never edited after its commit (tags `creature_builds/<page>/<version>`). `versions.json` names the `default` the speaktome.dev landing redirects to; Oracle serves this folder at `/creature_builds/`. Not dev pages (user-made pages in the site map). Start at `creature_builds/README.md`. |
| `fftfree/` | Header-only C++ FFT library (Eigen-based, Cooley–Tukey/Stockham, C API). |
| `geometry/` | "Guardian Geometry Engine" — C++ vectorized geometry/DEC (Discrete Exterior Calculus) library. Has its own `AGENTS.md`. |
| `lfsavoider/` | PowerShell/bash tooling to strip Git LFS from a repo and archive large binaries to GCS instead. |
| `meta-nn/` | Python "graph-shaped meta network" training/orchestration workspace. |
| `nodus/` | C++ graph editor/runtime: canvas and table ABIs, plugins/repository ingestion, headless surfaces, KernelIR, and the shared tensor substrate. Actively developed and integrated with `spectral-analyzer`; see `NODUS_PLUCK_HANDOFF.md`. |
| `pcb/` | Python PCB layout / fluid-sim GUI application. |
| `pigeon/` | Python research project: "Bicameral Network for Provenance-Preserving... Neural and Logical Graph Refinement." |
| `socio_karma_module/` | Small Python social-simulation module (acts/graph/audio) plus one audio asset. |
| `socratic/` | Python "socratic_precept_graph" — spaCy/sentence-transformers concept-graph extraction from conversational text. |
| `speaktome/` | Multi-project Python repo (beam search controllers, `laplace`/DEC utilities, `tensorprinting`, etc.) sharing one venv. **Home of this tree's actual agent-behavior guidance** — see above. |
| `spectral-analyzer/` | "Pluck" — graph-driven audio/instrument simulation plus GPU-accelerated optics, cameras, and real-time 3D rendering. Its original CQT analyzer remains one subsystem. Being integrated with `nodus`; see `NODUS_PLUCK_HANDOFF.md`. |
| `string_core/` | Tracked design and future implementation home of **Token Orchard**, a graph-native integer string core, batched service, and compiler target. Start at `string_core/README.md`. |
| `transmogrifier/` | Legacy standalone snapshot of graph/tensor and `BindingMembrane` experiments. Active Transmogrifier code is integrated into `turing/src/transmogrifier/`; see `transmogrifier/README.md`. |
| `turing/` | Python compiler/runtime research spanning managed scientific time, abstract tensors, SSA and graph compilation, analog tape execution, cellular simulation, Riemannian blocks, and the integrated Transmogrifier package. Has its own `AGENTS.md`. |
| `wheelhouse/` | **On indefinite hiatus (owner, 2026-11-11).** Self-contained template for building a Git-LFS-free pip wheelhouse; companion to `lfsavoider/`. Do not start work here, and do not try to bring it to a pushed state: its local default branch holds two commits that cancel each other (`e37f6a0`, `c34733f`) and reference Git LFS objects that are not on this machine, so its push is refused. It is not in the branch policy and is not cleaned. |

If you land in this directory and aren't sure which subfolder you should be
in, ask — the number of repositories and linked worktrees makes choosing the wrong one easy.

## What's in `_quarantine/` (moved 2026-07-25, reversible)

None of these are ecosystem subrepos; all were untracked by this repo. Moved
aside to cut ~3 GB+ of duplicate/noise clutter from the top level. To restore
any of them, just `mv _quarantine/<name> .` back.

| Path | Why it was quarantined |
|---|---|
| `New folder/` | Empty, stray Windows-created folder. |
| `ampgit/` | Near-duplicate of `amp/` (same `AGENTS.md`, same filenames) — a second working copy (~445 MB). |
| `codex/` | Clone of OpenAI's Codex CLI (third-party tool); its remote points at `codex-personal.git` — a redundant checkout of `codex-personal/`. |
| `codex-personal/` | Your fork of OpenAI's Codex CLI — a third-party coding-agent tool used *for* dev, not part of the ecosystem. |
| `codex-rs/` | 4 KB orphaned fragment — just a `core/` subdir, no `.git`; a stray partial copy of the Codex Rust tree. |
| `debug_sandbox.rs` | Scratch Rust file calling `codex_core`/`codex_common` — a Codex debugging harness, wired to nothing here. |
| `emdashtoken.py` | One-off script scanning the `cl100k_base` tiktoken vocab for em-dashes. |
| `fftfree-old/` | Superseded "-old" duplicate of `fftfree/` (identical README) — ~2.5 GB. |
| `geometry.zip` | Redundant zip backup of the live `geometry/` repo. |
| `src.zip` | Orphaned archive of an unrelated `src/` python tree — no matching unpacked dir. |
| `turing_abstract_nn_renders/` | A single `input_prediction.gif` render output from `turing`, not a project. |

---

## Agents: you will not out-design what is already here

Read this before touching anything.

### You will not do a better job than the systems already here

This repository holds complex, finished systems: a whole-program source
compiler with one sanctioned entry, a managed-dt runtime with its own
save/restore, an extended-precision tensor type, symbolic laws that are the
numerical truth. Each was built deliberately, over a long time, against
measured failures. An agent arriving cold cannot see those measurements and
cannot out-design what they produced.

So:

- **Never "find a better way."** If the task names a mechanism, use that
  mechanism as it is spelled. If the task can be done with an existing
  system, use the existing system. Do not write a stand-in, a wrapper that
  duplicates it, a "simpler" version, a convention of your own, or a
  tolerance that papers over a result you did not understand.
- **You were not given axes of freedom.** A closed instruction is a closed
  instruction. When you notice yourself choosing between designs, stop: the
  choice is not yours, and the correct answer is usually "the one that is
  already here."
- **Do not add your own machinery next to a system to avoid learning it.**
  Learning it is the job. Writing around it is the failure.
- **When something seems wrong, the system is right until proven otherwise.**
  Read more before editing. Compare against the more developed lane (LLVM and
  Fortran are more developed than C). Measure before claiming.
- **When you are unsure, stop and ask one precise question.** Do not run
  probes, tests or edits while the question is open. Do not restate the
  instruction back in your own words as if it were a plan.
- **"Keep it what it was" means revert to the working state**, not layer
  another change on top.

### Concretely

- The dt system (`turing/src/common/dt_system`) is used AS IS. Engines
  register their columns as parameters; the dt system saves and restores
  them. No runner, table, snapshot, or rebind convention of your own.
- The source compiler's public entry is
  `src.compiler.fortran_c_shell.lower_ast_source_to_ssa`. A global-scope
  program becomes compilable by wrapping it in one function that takes the
  columns; you do not pick an inner function and call it "the entry".
- Say which "abstract tensor" you mean: a **tensor law** is AbstractTensor
  Python that Turing lowers; a **tensor row** is a Nodus row
  (`abstract_tensor.*`), and rows joined in a table are a **row program**.
  `nodus/docs/TENSOR_NAMES.md` has the full list.
- `AbstractTensor` and `Precision` are the numerical substrate. Precision
  enters at the AbstractTensor stage by promoting operands
  (`Precision.of`); you do not reimplement it in SymPy or validate around it.
- SymPy laws are the truth. Identities that remove cancellation are
  welcome; anything that changes the physics is not.

If you cannot do the task with what is here, say so. Do not ship a
substitute.
