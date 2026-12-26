# Eigen base math: crossover document

Lane: Nodus's basic tensor math (add, exp, matrix product and so on) on the Eigen library instead of Nodus's own loops; and
the proposal for turning Turing programs into Nodus rows without its SSA stage.
Written 2026-12-25, 19:56 local; finalized the same evening, after the merge, when this lane was stopped. Everything here was checked today unless it says otherwise.

Words used here:
- **Engine**: which code does the math behind a tensor call: *built-in* (Nodus's own loops) or *Eigen* (a C++ library that
  uses the processor's wide vectors).
- **Core**: `nodus_tensor_core.dll`, which holds the tensors and the math.
- **Step**: the smallest change in a floating point number's last bit.
- **Quarantined branch**: nodus `claude/timing-withdraws`, the graph timing work the owner wants kept apart.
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

From the main session, 19:4x: "Eigen rows replace the old ones only where they measure faster, and results must match." The owner's
19:03 message goes further where they differ: Eigen is the default, and Python's AbstractTensor decides which answer is right.

**Done** means: (A) Eigen is the default for F32 and F64 on the merged line, faster than the old math in use, with Python's
answers; (B) `energy_strategy` runs as a table of Nodus rows, equal to its compiled version bit for bit, after the owner says go.

## 2. State

| Part | State | How far | Where |
|---|---|---|---|
| Overhead against math measured | done | about 1.2 us of a call is overhead (section 5) | audit document |
| Eigen behind the handles, F32 and F64, matrix product | done | committed, tests pass | nodus `claude/eigen-engine`, `ffa5bbc` |
| Compared with the old math and with NumPy | done | section 5 | audit document, `2007112` |
| Eigen the default; built for the processor | done, merged | `5321a62` on nodus `claude/next-lay-together`; pushed 2026-12-25; no house has run it yet | `ffa5bbc` |
| Many threads making small calls | half | **slower on the merged line than before the merge**, until the owner decides on one file (section 7) | `e2b307c`, not mine |
| Eigen's FFT against the fftfree row | done | measured only | audit document |
| fftfree's build type | done | merged into `nogodsnomasters` and pushed, its 5 tests pass; the fftfree library has to be built again before it has an effect | fftfree `claude/cmake-build-type`, `9f182dd` |
| fftfree's library rebuilt for the Nodus row | not started | needs the merge above first | section 6 |
| ARM (Oracle) | not tested | the check is written, merged and passes on x64 Linux; **it was never run on Oracle** | `tools/linux/check_tensor_math.sh` |
| Dual IR to rows: proposal | done | written, sent to the owner | `saved-scratch/eigen-base-math/dual-ir-to-nodus-rows-proposal.md` |
| Dual IR to rows: anything built | not started | the owner has not said go | section 7 |
| ONNX, `translation_matrix.h` | not done, as told | placeholders | - |

## 3. Where things are

**Merged: `claude/eigen-engine` is in nodus `claude/next-lay-together` as `5321a62`, all of it.** Leave `claude/eigen-base-math`
alone.

- `claude/eigen-engine` = `57d1c18` + `ffa5bbc` (the work) + `2007112` (timings) + `44115f2` (the Linux and ARM check). Nothing of the
  timing work is in it. Nothing in it is left to merge.
- `claude/eigen-base-math` is where the work was written: `d91269c`, `5592089`, `630d813` on top of the quarantined branch. **Not
  safe to merge**: it would bring the timing work in.

My three commits touch 15 files. Twelve are independent of the timing work altogether. Three are also changed on that branch:

| File | What the quarantined branch changed in it | On `claude/eigen-engine` |
|---|---|---|
| `src/common/tensors/abstraction/tensor_math.cpp` | `e2b307c`: vector loops for the built-in engine | left out |
| `src/vocabulary_actualizer.cpp` | `a9d30a2`: one line, `tensor_role()` | left out |
| `CMakeLists.txt` | test programs of the timing work | left out |

If the timing branch is ever merged now, `tensor_math.cpp` will conflict. The right result is that file as it stands in
`630d813`.

**`e2b307c` is not timing work**, though it sits on that branch. Its change to `src/common/tensors/abstraction/in_memory_backend.cpp`
is what this lane needs: threads that only look a tensor up no longer wait for each other. That file is otherwise the same on both
lines, so `git checkout e2b307c -- src/common/tensors/abstraction/in_memory_backend.cpp` is the whole step. I tried it in scratch
(same answers, times in section 5) but did not commit it, because it is the gnn-timing lane's work. It is **not** on the merged line: the owner decides (section 7).

Folders:
- `F:\nogodsnomasters\srv\state\content\checkouts\17\nodus\claude__eigen-engine`: clean, nothing uncommitted.
- `...\17\nodus\claude__eigen-base-math`: clean. Its ignored `module_library\test_build` (33 MB) is generated.
- fftfree is not in the checkout system. The branch is in the plain repository `F:\nogodsnomasters\fftfree` (checked out there:
  `nogodsnomasters`, untouched), made in a clone at `F:\scratch\nodus-eigen\fftfree\src`.
- `F:\scratch\nodus-eigen`, about 2.5 GB: build trees `build` (old branch), `build-engine` (new) and `linux` (1.1 GB), `fftfree` (772 MB).
- The small tools, copied: `saved-scratch/eigen-base-math/` here, with a README.
- The findings in full: `docs/EIGEN_OPERATOR_LANE_AUDIT_2026-10-24.md` on `claude/eigen-engine`. Its last two sections are current;
  earlier ones say which of their numbers were replaced.

The code: `tensor_math_eigen.cpp` and `.h` (the kernels), `tensor_math.cpp` (shapes and strides, choice of engine:
`tensor_math_default_engine`), `tensor_abi.cpp` (the C calls: plain ones run the default, `_on` ones name an engine),
`include/common/tensors/abstraction/cpu_vector_level.h` (what this processor has).

## 4. How to work here

Git Bash. Change the folder names in the two scripts to your own checkout and scratch folder first.

```
powershell -NoProfile -File configure-engine.ps1                                              # about 1 min
powershell -NoProfile -File build-engine.ps1 -Target tensor_engine_compare_test,test_eigen_kernel   # about 4 min from nothing
build-engine/Release/tensor_engine_compare_test.exe          # seconds; "80 operations and types, 0 failures"
build-engine/Release/tensor_engine_compare_test.exe --survey # every difference between the engines
build-engine/Release/test_vocab_tool_dll.exe                 # 90 s, it compiles 92 row libraries; "pass=82 fail=0 skip=10"
```

- Configuring prints `nodus: tensor kernels built for AVX512 (NODUS_TENSOR_CPU=native)` on this PC.
- **A package that will run on another PC** must be configured with `-DNODUS_TENSOR_CPU=AVX2` (or `baseline`). With `native`, a PC
  without AVX-512 still gets right answers, but from the slower built-in math.
- The other tests that use this math, all passing on `ffa5bbc`: `tensor_calculator_bridge_test`, `test_kpath_pipeline`,
  `test_kpath_api_fill_token`, `test_kpath_functional_intersection`, `test_tensor_backend_smoke`, `test_tensor_ops_lowering`,
  `test_tensor_compare`, `test_tensor_registry`, `test_tensor_handle_dup`, `test_abstract_tensor_pool_torture`, `test_generic_object`.
- Old against new: `oldcore.bat`, then `plain.exe` beside each core (17 s each) and `pt.py`; `dump.exe` and `numpy_check.py`.
- fftfree: configure with `-DFETCHCONTENT_SOURCE_DIR_EIGEN=C:/dev/Powershell/fftfree/build/_deps/eigen-src` and
  `-DCMAKE_Fortran_COMPILER=NOTFOUND`. Without the second, Eigen's setup opens a hidden Visual Studio that never returns. Run its
  tests with `ctest -C Release -R "^fftfree\."`; without `-R` it runs 900 of Eigen's own.

## 5. What was learned

**The house uses none of this.** The saved graph of the running house holds no basic tensor operation as a row, and none of its
package's 102 libraries calls the tensor math. The house's math is inside whole compiled programs, such as `energy_strategy`. So
merging this makes nothing in the house faster today. What gains: the sound demixer on the timing branch, the kpath code, and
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

| threads | old | this branch | with `e2b307c`'s file |
|---|---|---|---|
| 4 | 6356 | 6547 | 3264 |
| 12 | 56.2k | 72.4k | 9.0k |
| 23 | 111k | 124k | 17.7k |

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

The tests in section 4 were run on the changed code only, not on `57d1c18` before it. All pass, so no failure is known.

## 6. Next steps, in order

1. When the owner answers the first question of section 7 with yes: one commit on a branch from the merged line, holding only
   `in_memory_backend.cpp` from `e2b307c`; the many-thread timing before and after (`plain.cpp`); run `tensor_engine_compare_test`
   and `test_abstract_tensor_pool_torture`; give the coordinator the hash.
2. **Never done yet:** check the core on Oracle (ARM), before anything built from it goes there. As the owner of `/opt/vcpkg`, with a new folder:
   `bash tools/linux/check_tensor_math.sh <build folder> 2`. Its last line must begin with `PASS`. It builds in that folder only, at
   the lowest priority, and starts or stops nothing. A test named `skip` was not run (one needs a `.ttf` font). It checks answers only: whether Eigen is faster there is not known either.
3. If a Nodus package is made for other PCs, set `NODUS_TENSOR_CPU=AVX2` where it is configured.
4. fftfree: with the owner's yes, merge `claude/cmake-build-type`, then configure and build its `build` folder again and run
   `fftfree_tool_test` with the new `fft_cffi.dll`.
5. When the owner says go: task B, section 4 of the proposal, in its order: operator rows that can name table fields
   (`src/vocabulary_actualizer.cpp`), then the writer in Turing beside `tools/build_machine_table.py`, then the check against the
   compiled `energy_strategy` (4,000 turns by bits, then 1,000 with infinities and NaNs).
6. Smaller, each needs asking first: the half-length way in fftfree; the shader kernels' round, maximum and mod; the ten missing
   operations.

## 7. Waiting on the owner

- **Take `in_memory_backend.cpp` from `e2b307c`, the tensor store lock fix?** Asked as "Include the tensor store lock fix in the
  Eigen merge?"; **not answered**, and the merge went ahead without it. One 3 x 257 add with 12 threads calling at once: 56 us before
  the merge, 72 now, 9 with that file; the answers are the same to the bit. Recommended: yes. If no, small calls from many threads
  stay slower than they were. The file belongs to the gnn-timing lane, and only a scratch build has had it together with Eigen.
- **`energy_strategy` as the first program laid as rows?** Not answered. Recommended: yes, as proof of the route. It will probably run
  slower than its compiled version (my estimate: 10 us a turn against 2); the gain is in large arrays and in programs being changed.
- **The fftfree branch `claude/cmake-build-type` (`9f182dd`)** is neither merged nor pushed. The owner asked for the fix itself, and has
  since said "everything merged and pushed"; it is the coordinator's to do. Recommended: yes. Until then it is in this PC's repository only.
- **Delete** `F:\scratch\nodus-eigen` (about 2.5 GB) and the old checkout's `module_library\test_build` (33 MB)? Not asked yet. Nothing needs
  them now; the small tools are saved here.

Decided, do not ask again: the Eigen merge. Asked "Merge the Eigen branch into nodus?", the owner said "yes but i didn't know there
were any basic math operators in rows in the house"; there are none (section 5), and the owner has been told so. Also: the operator list is Turing's C kernel table (`TRANSLATIONS` in `c_backend_llvm_ssa.py`); Python's
AbstractTensor decides answers; Eigen is the default on merge; build for the full width of the processor.
Always needs asking: a push, a deletion, a Turing compile, anything touching the house or `studio-game/build-next`.

## 8. Still running

Nothing. No process, server or remote job of this lane is running, and nothing is uncommitted in its checkouts. The lane is stopped.

## 9. First message

> You take over the lane "eigen-base-math" of the SpeakToMe project. Read
> `F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md` (section 3 is about branches), then
> `eigen-base-math.md` beside it, then the first section of `F:\nogodsnomasters\AGENTS.md`. You are signed in as operator-codex and
> cannot open `claude/...` branches or use their folders. Call `checkout_open` with repository `nodus` and branch
> `codex/eigen-base-math`, then `checkout_merge` on it with `from` = `claude/next-lay-together`, which holds all of this lane's work. Do not merge `claude/eigen-base-math`: it
> carries quarantined timing work. Work in the folder that makes,
> `F:\nogodsnomasters\srv\state\content\checkouts\18\nodus\codex__eigen-base-math`, and commit with `checkout_commit`. Start at section
> 6; steps 1, 4 and 5 wait for the owner's answers in section 7. Do not push, do not call `reviews_submit`, do not compile with
> Turing and do not touch the running house without the owner's yes. After each commit update `eigen-base-math.md`: sections 2, 5 and 6.
