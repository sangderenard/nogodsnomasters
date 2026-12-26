# Eigen base math: crossover document

Lane: Nodus's basic tensor math (add, exp, matrix product and so on) on the Eigen library instead of Nodus's own loops; and
the proposal for turning Turing programs into Nodus rows without its SSA stage.
Written 2026-12-25 and rewritten the same night, when the owner ended this lane's work under Claude. All of it is merged. Nothing here
needs a branch, folder or conversation of the lane that wrote it. Everything was checked that day unless it says otherwise.

Words used here:
- **Engine**: which code does the math behind a tensor call: *built-in* (Nodus's own loops) or *Eigen* (a C++ library that
  uses the processor's wide vectors).
- **Core**: `nodus_tensor_core.dll`, which holds the tensors and the math.
- **Step**: the smallest change in a floating point number's last bit.
- **The tuner**: the graph timing work with its sound network, merged into Nodus as `3f56e009` the same night.
- **Dual IR**: Turing's form of a program as a dependency graph plus control flow, before SSA (its lower, compiler form).

## 1. The task

### A. Eigen. The brief, from the gnn-timing session, 2026-12-25 18:23

"bring Nodus's Eigen lane up to where it can carry the base tensor math, and measure whether it should." Its steps:
1. "Measure first, one thread and many: how much of a tensor call is math and how much is overhead (finding the handles, copying
   descriptions, allocating, locks), for small tensors (3 x 257 F32) and large ones, per operation. Eigen only helps the math share."
2. "Extend Eigen behind the existing tensor handles, keeping one kind of handle: the same shape, stride and broadcast rules as the
   built-in math, refusals tested, F32 and F64, then the matrix product".
3. "Compare every operation with the built-in math over broadcasts, infinities, NaNs and empty tensors, and say where rounding
   differs."
4. "Report a table of operation, size, built-in time and Eigen time, with your recommendation on where the swap pays. Do not switch
   the default without the owner's word." (**Replaced** at 19:03, below.)

"ONNX in Nodus is a 15 line placeholder ... note them, do not build them." "Rules: no Turing compiles, pushes, merges or deletions
without the owner's OK; do not touch the running house; scratch under `F:\scratch\nodus-eigen`, never on C:; at most 4 parallel
compiles; commit only your own files on your own branch."

### B. The owner's messages here, 2026-12-25, word for word

- 18:43: "so the eigen backend was set up well enough that you were able to get to having eigan operators behind the scenes? because
  after this is done, then we need to look at getting the turing compiler's dual IR, process graph scheduled dependency plus control
  flow, and directly converting the operators over into nodus rows, avoiding the need for many compiles to ever have to even go to ssa"
- 18:50: "Do this task here: “Turing dual IR straight to Nodus rows”" (the card's brief: a written proposal; build nothing first)
- 18:52: "There is a file somewhere that is the fundamental operator set that abstract tensor needs for the compiling of everything
  else, you don't want to try to copy everything, you want to try to copy that precise list"
- 18:53: "also don't drop the eigen work I wanted both things done here but nothing just ended"
- 19:03: "python abstract tensor is who makes the rules but the c backend probably has you know, that's the llvm complete set so sure,
  I want you to finish the eigen work  and making it the default backend I think whenever the work gets merged, because iirc it
  outshines our personal work in all cases because it uses SIMD, we should check it's config and make sure it takes maximum advantage
  of the running computer, too, when it compiles."
- 19:15: "if eigan has fft you might want to test it against the fftfree row"
- 19:19: "let's set cmake build type because that amounts to a misconfiguration" (about the fftfree repository)
- about 19:50, to "Merge the Eigen branch into nodus?": "yes but i didn't know there were any basic math operators in rows in the house"
- then: "why are there locks in the tensor store" (answered, section 5)
- to the main session, which passed it on: "sorry you can get everyone's documents finalized and their work stopped and everything
  merged and pushed"
- later, to "Should the tensor store lock fix be added to Nodus?": "Add it"
- to the main session, which passed it on: "I do want the tuner material folded in now it's doing very well and has eigen work that we
  also need everything using for speed when it would otherwise have used a basic math operator row, you know, as it is apropriate where
  it's apropriate."
- to the main session, for every lane: "you don't have a branch anymore, nobody has a branch, and you can tell the coordinator to tell
  everyone this. YOU ARE RELINQUISHING ALL YOUR WORK. YOUR BRANCH NO LONGER EXISTS IT WILL BE DELETED. YOUR WORK AND ALL YOUR
  DOCUMENTATION IS TO BE PRESENTED TO THE COORDINATING CONVERSATION TO PRESENT WITH PROMPT TO CODEX. YOU WILL NOT CONTINUE ANYTHING
  LATER, YOU WILL NOT HAVE A COPY SO "ITS SAFE" YOUR TIME ON THIS PROJECT IS DONE AND YOU ARE TO LEAVE A JOB THAT IS READY TO OCCUPY"

From the main session, 19:4x: "Eigen rows replace the old ones only where they measure faster, and results must match." The owner's
19:03 message goes further where they differ: Eigen is the default, and Python's AbstractTensor decides which answer is right.

**Done** means: (A) Eigen is the default for F32 and F64, with Python's answers (reached), and code that does large array math in its
own loop uses it where that is faster (section 6); (B) `energy_strategy` runs as a table of Nodus rows, equal to its compiled version bit for bit, after the owner says go.

## 2. State

| Part | State | How far |
|---|---|---|
| Eigen behind the tensor handles, F32 and F64, matrix product; the default; built for the processor | done, merged | `5321a62`; in Nodus's default branch |
| Threads that only look a tensor up no longer wait for each other | done, merged | `2ae06be`; in the default branch |
| The tuner together with both | merged | `3f56e009`. Built from a clean copy with the scripts saved here: 7 of the tests in section 4 pass, among them all 80 operations. The other seven and Linux were not run on it. It was not in the default branch when this was written |
| Compared with the old math and with NumPy; timed | done | section 5 |
| Used by the house | no house has run it yet | nothing in the house calls it (section 5) |
| Loops elsewhere that Eigen would suit | surveyed and timed, nothing changed | the list in section 6 |
| ARM (Oracle) | not tested | the check is merged and passes on x64 Linux; **it was never run on Oracle** |
| Eigen's FFT against the fftfree row | done, measured only | section 5 |
| fftfree's build type | done, merged and pushed | `9f182dd` in fftfree's `nogodsnomasters`; its 5 tests pass |
| fftfree's library built again for the Nodus row | not started | its `build` folder still has the old settings |
| Dual IR to rows | proposal written, nothing built | the owner has not said go (section 7) |
| ONNX, `translation_matrix.h` | not done, as told | placeholders |

## 3. Where things are

In Nodus, under `src/common/tensors/abstraction/`:
- `tensor_math_eigen.cpp` and `.h`: the kernels.
- `tensor_math.cpp`: shapes and strides, and the choice of engine (`tensor_math_default_engine`).
- `tensor_abi.cpp`: the C calls. Plain ones run the default; `_on` ones name an engine.
- `in_memory_backend.cpp`: the tensor store and its locks.
- `include/common/tensors/abstraction/cpu_vector_level.h`: what this processor has.
- `docs/EIGEN_OPERATOR_LANE_AUDIT_2026-10-24.md`: the findings in full. Its last sections are current; earlier ones say which of their
  numbers were replaced. The branches it names are gone; all they held is merged.
- `tools/linux/check_tensor_math.sh`: the Linux and ARM check.

fftfree is a repository of its own, `F:\nogodsnomasters\fftfree`, and is not in the checkout system.

Beside this page, `saved-scratch/eigen-base-math/`: the build scripts, timing programs and comparisons, with a README; and
`dual-ir-to-nodus-rows-proposal.md`.

## 4. How to work here

Git Bash. Copy `saved-scratch/eigen-base-math/` into a scratch folder of yours on F: and work there. Set `C` to your checkout and `W` to that
folder, both written with `/`, as in `F:/scratch/codex-eigen`.

```
powershell -NoProfile -File configure-engine.ps1 -Source $C -Work $W          # about 1 min
powershell -NoProfile -File build-engine.ps1 -Work $W -Target tensor_engine_compare_test,test_eigen_kernel   # about 4 min from nothing
build-engine/Release/tensor_engine_compare_test.exe          # seconds; "80 operations and types, 0 failures"
build-engine/Release/tensor_engine_compare_test.exe --survey # every difference between the engines
build-engine/Release/test_vocab_tool_dll.exe                 # 90 s, it compiles 92 row libraries; "pass=82 fail=0 skip=10"
```

- Configuring prints `nodus: tensor kernels built for AVX512 (NODUS_TENSOR_CPU=native)` on this PC.
- **A package that will run on another PC** must be configured with `-DNODUS_TENSOR_CPU=AVX2` (or `baseline`). With `native`, a PC
  without AVX-512 still gets right answers, but from the slower built-in math.
- The other tests that use this math, all passing with the lock fix in (`bdb02dd`): `tensor_calculator_bridge_test`, `test_kpath_pipeline`,
  `test_kpath_api_fill_token`, `test_kpath_functional_intersection`, `test_tensor_backend_smoke`, `test_tensor_ops_lowering`,
  `test_tensor_compare`, `test_tensor_registry`, `test_tensor_handle_dup`, `test_abstract_tensor_pool_torture`, `test_generic_object`.
- Old against new: `oldcore.bat`, then `plain.exe` beside each core (17 s each) and `pt.py`; `dump.exe` and `numpy_check.py`.
- fftfree: configure with `-DFETCHCONTENT_SOURCE_DIR_EIGEN=C:/dev/Powershell/fftfree/build/_deps/eigen-src` and
  `-DCMAKE_Fortran_COMPILER=NOTFOUND`. Without the second, Eigen's setup opens a hidden Visual Studio that never returns. Run its
  tests with `ctest -C Release -R "^fftfree\."`; without `-R` it runs 900 of Eigen's own.

## 5. What was learned

**The house uses none of this.** The saved graph of the running house holds no basic tensor operation as a row, and none of its
package's 102 libraries calls the tensor math. The house's math is inside whole compiled programs, such as `energy_strategy`. So
merging this makes nothing in the house faster today. What gains: the tuner's sound network, whose tables are rows of basic operations, the kpath code, and
whatever is laid as rows of basic operations later, which is what task B would do.

**Times**, ns a call, old math of `57d1c18` / new, best of 4 alternating runs, Ryzen 9 7900X, one thread:

| | 3 x 257 | 1024 x 1024 |
|---|---|---|
| F32 add | 2547 / 1241 | 1.81M / 97.7k (19x) |
| F32 exp | 2911 / 1184 | 2.63M / 457k (5.7x) |
| F32 round | 2666 / 891 | 4.74M / 70k (67x) |
| F32 matrix product, 1024 cubed | | 2.42 s / 18.7 ms (129x) |

- From 3 x 257 up, none of the 80 is slower. Tensors of one element are up to 6 % slower (50 ns).
- pow, tan and the inverse and hyperbolic functions gain little; they still call the C library. Eigen's own vector pow was tried and
  dropped: slower in F32, up to 122 steps off in F64.

**Many threads at once**, median ns for one 3 x 257 add:

| threads | before Eigen | Eigen | Eigen and the lock fix |
|---|---|---|---|
| 4 | 6356 | 6547 | 3264 |
| 12 | 56.2k | 72.4k | 9.0k |
| 23 | 111k | 124k | 17.7k |

Measured again before and after the fix on Nodus as it was that evening (`4056047`): 12 threads 66.5k and 11.6k, 23 threads 151k and 24.4k, one
thread the same. The answers are the same to the bit, all 14 tests of section 4 pass, and so do four of them on Linux. None of those
tests uses the store from several threads, so I wrote one (`race.cpp`, saved here): 22 threads look up, add, replace and destroy the
same tensors, also in a store so small that it must grow. Nothing was read wrong and nothing was left over. It was not run in the house.

**Why the store has locks.** All tensors of a process share one memory arena and one table of ids. Freed ids and memory are used
again, and a full arena is replaced by a larger one, which moves the data. One lock (`g_lifecycle_mu`) keeps a tensor from being
freed or moved while another thread looks it up; a second (`lease_mu`) guards the list of free memory. The math itself runs outside
both. The first lock came in with `38365ec` (2026-12-21); lookups had none before. One add takes it nine times by
the count in `e2b307c`'s own comment, shutting every other thread out each time, and that is the queue seen above. Looking up
does not need that: many threads may read at once, and only making, moving or freeing a tensor has to be alone.

**Answers.** Round, maximum, minimum, mod and floordiv now equal NumPy in every one of about 200,000 values each; the old math did
not (it rounded ties away from zero, dropped NaNs, and its mod was off for large quotients). exp and log differ from NumPy by up to
2 steps, sin and cos by 1, F32 tanh by 4. So "results must match" holds as *match Python*, not *match the old math to the bit*.

**FFT.** On the row's own call (real input) Eigen's is usually faster, because it uses a transform of half the length. On complex
batches of 8 or more, fftfree is 1.3 to 3.7 times faster. Recommended: keep fftfree and give it the half-length way for real input.

**fftfree's build.** Its processor check could never succeed on Windows, so it always built for the narrowest vectors; setting the
build type alone would have passed Visual Studio flags meant for GCC. Both fixed. Link-time optimisation makes it slower with Visual
Studio (53 against 37 us for one 4096-point frame), so it is off there.

**Faults found and not fixed**
- `kernel_eigen.cpp` and `kernel_spirv.cpp` (the shader kernels) still have the old round, maximum and mod.
- Turing's C kernels compute mod and floordiv as `a - floor(a / b) * b`, which is not what its Python side answers.
- Ten operations are refused by both engines: sign, sigmoid, and the bitwise, shift and logical and/or ones.
- A large matrix product uses one thread unless `NODUS_TENSOR_OP_THREADS` is 2 or more (that was so before).
- `fftfree/build/Release/fft_cffi.dll` is from 2025-11-05 and has no `fft_init_full_v3`, so the `nodus.fftfree` row refuses it.

The tests in section 4 were run on the changed code only, not on the code before it. All pass, so no failure is known.

## 6. Next steps, in order

**First: loops that should use Eigen.** The owner: "everything using for speed when it would otherwise have used a basic math operator
row ... where it's apropriate." I read `src`, `include` and `module_library/source/tools` as of `3f56e009` for loops doing array math.

- **Rows of basic operations already use Eigen.** The rows Nodus builds in (`abstract_tensor.mul` and so on, made by
  `src/vocabulary_actualizer.cpp` and `abstract_tensor_graph_ir.cpp`) call the tensor math. The tuner's sound network is laid from
  those. Exceptions: sum and mean (entry 3), and the ten operations neither engine has (section 5).
- `module_library/source/tools/abstract_tensor_*.py`, 71 files, are the same operations compiled one by one through Turing, with loops
  of their own. I found no table that uses them. Lay the built-in rows instead; nothing needs converting.
- **Most of the house's math is in compiled Turing programs**, not in loops of its rows. This list cannot speed those up; item 5 is
  the way there.

**Done since (coordinator, 22:40): entries 1 and 2**, nodus `9bd9192`, `house/display_curve.h`. The headers were not needed: the rows call
`nodus_tensor_scalar(POW)`, which runs on Eigen. A monitor's picture 13.2 to 6.1 ms; 17 of 10.5 million bytes 1 of 255 apart
(`tests/display_curve_test.cpp`). Not laid yet. Start at entry 3.

The order is my estimate. The house was not running, so I have no time per row from it. The times are of the loop alone, copied into a
small program, best of many runs on the Ryzen 9 7900X. No row includes Eigen today, and I did not check how a row's build would find
its headers: **settle that before entry 1**.

| | Where | What, and usual size | Now / Eigen | Same answers? | In the house? |
|---|---|---|---|---|---|
| 1 | `house/hdr_board.h:26-33` (`encode`, `sample`), used by `house/hdr_board.cpp:144-149` and `house/phong_raster.cpp:4577-4580`, `5933-5935` | Light to screen brightness, a power per colour. 640 x 360 x 3 for a monitor picture; up to 2048 x 1024 x 3 **every frame** when the player's lens is too wide for a flat picture | 13.2 / 4.1 ms a monitor picture. By the same rate, 120 / 37 ms for the largest wide view | 14 of 5.2 million brightnesses give a byte 1 of 255 apart (Eigen in F32) | yes |
| 2 | `house/phong_raster.cpp:4522-4527` (`bmp_of`) | A saved still's gamma, a power per colour, 1280 x 720 x 3 or more | 37 / 6.5 ms a still | 30 of 66.6 million values are 1 of 255 apart in F32. In F64 none are, but it takes 35 ms | yes, per still |
| 3 | `src/common/tensors/abstraction/tensor_math.cpp:9825-9850` | Whole-tensor sum and mean, any size | F64, 1M values: 590 / 59 us. F32: no gain, because it adds up in F64 | the last bits can change: another order of adding. Compare with Python first | no |
| 4 | `radio_source.cpp:246-254` | The radio's window, with a cosine per sample worked out again each time, 2048 or 4096 samples | 8 or 16 us / under 1 us with the window kept in a table | yes, to the bit | no |
| 5 | `src/raytrace_3d.cpp:86-106`, and the blur in `src/raytrace_2d.cpp` | Blur of a light field, in the Nodus editor's stage | not timed | last bits | no |
| 6 | `path_places.cpp:35-37` | Smoothing of a room's walking picture, once a map | not timed; a simple loop already | last bits | only when a map is walked |

**Looked at and not worth changing:**
- `house/heavens_atmosphere.cpp:200-226`, the sky (32 x 64 texels, 8 steps, 3 colours): 174 / 123 us, only when the sky is filled again.
- `house/heavens_clouds.cpp:241-256`, the clouds (128 x 32): about 250 us each half second of game time, nearly all of it whole-number hashing.
- `space_mic.cpp:78-81` (32 x 128 a source): 1.8 / 1.1 us. `radio_fft_bands.cpp:45-70`: small; its transform is already the fftfree row.
- `house/panorama_projection.h:80-100` and `house/phong_raster.cpp:4923-4945` pick pixels by direction, which is not Eigen's kind of work.
- `house/pond_ground.cpp:1376-1384`: a search over records, not arrays. It would need another layout first.
- Vectors of 3 or 4 numbers, 4 x 4 matrices, or a few dozen values: `walk_world.cpp`, `walk_collide.h`, `pose_change.h`,
  `slime_core.cpp`, `avatar_*.cpp`, `projectile_geometry.cpp`, `light_board.cpp`, `estate_backbone.cpp`, `pather.h`, `path_work.h`,
  `src/rope_sim.cpp`, `space_source.cpp`, `space_listener.cpp`. A tensor call costs about 1.2 us before any math.
- `kernel_eigen.cpp` already uses Eigen, and only its test calls it.

Read less closely, by a search for such loops and not line by line: `src/common/tensors/abstraction/kpath/` (about 300 loops, mostly
geometry; none in the house) and the convolution, gather and per-axis loops of `tensor_math.cpp`, which only kpath and tests call.

For each entry: time the row before and after, compare every output byte, and take it only if it is faster.

**Then:**

1. **Never done yet:** check the core on Oracle (ARM), before anything built from it goes there. As the owner of `/opt/vcpkg`, with a
   new folder: `bash tools/linux/check_tensor_math.sh <build folder> 2`. Its last line must begin with `PASS`. It builds in that folder
   only, at the lowest priority, and starts or stops nothing. A test named `skip` was not run (one needs a `.ttf` font). It checks
   answers only: whether Eigen is faster there is not known either.
2. If a Nodus package is made for other PCs, set `NODUS_TENSOR_CPU=AVX2` where it is configured.
3. fftfree: configure and build its `build` folder again and run `fftfree_tool_test` with the new `fft_cffi.dll`.
4. Smaller, each needs asking first: the half-length way in fftfree; the shader kernels' round, maximum and mod; the ten missing
   operations.
5. When the owner says go: task B, section 4 of the proposal, in its order: operator rows that can name table fields
   (`src/vocabulary_actualizer.cpp`), then the writer in Turing beside `tools/build_machine_table.py`, then the check against the
   compiled `energy_strategy` (4,000 turns by bits, then 1,000 with infinities and NaNs).

## 7. Waiting on the owner

- **`energy_strategy` as the first program laid as rows?** Not answered. Recommended: yes, as proof of the route. It will probably run
  slower than its compiled version (my estimate: 10 us a turn against 2); the gain is in large arrays and in programs being changed.
- **Delete** `F:\scratch\nodus-eigen` (about 3 GB of build trees)? Not asked yet. Nothing needs it; what was worth keeping is saved here.

Decided, do not ask again: the Eigen merge. Asked "Merge the Eigen branch into nodus?", the owner said "yes but i didn't know there
were any basic math operators in rows in the house"; there are none (section 5), and the owner has been told so. The tensor store lock fix:
"Add it". Also: the operator list is Turing's C kernel table (`TRANSLATIONS` in `c_backend_llvm_ssa.py`); Python's
AbstractTensor decides answers; Eigen is the default; build for the full width of the processor.
Always needs asking: a push, a deletion, a Turing compile, anything touching the house or `studio-game/build-next`.

## 8. Still running

Nothing. No process, server or remote job of this lane is running, and nothing is uncommitted. The Claude conversation that did this
work has ended and will not come back to it.

## 9. First message

> You take over the lane "eigen-base-math" of the SpeakToMe project. All its earlier work is merged, and nobody else is working on it.
> Read `F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md`, then `eigen-base-math.md` beside it,
> then the first section of `F:\nogodsnomasters\AGENTS.md`. You are signed in as operator-codex. Call `checkout_open` with repository
> `nodus` and branch `codex/eigen-base-math`; it starts from the default branch. Work in the folder that makes,
> `F:\nogodsnomasters\srv\state\content\checkouts\18\nodus\codex__eigen-base-math`, and commit with `checkout_commit`. First run
> `git merge-base --is-ancestor 3f56e009 HEAD` there: if it fails, the graph tuner is not in your branch yet, so ask the coordinator
> before you change `tensor_math.cpp`, which it also changes. Then start at section 6, entry 1 of the table; settle first how a row's
> build finds Eigen's headers. Task B waits for the owner's answer in section 7. Do not push, call `reviews_submit`, compile with Turing
> or touch the running house without the owner's yes. After each commit update sections 2, 5 and 6 of `eigen-base-math.md`.
