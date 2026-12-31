# Oracle native ray tracing and the three-host render trial

2026-12-27. The Oracle ARM build rendered the authored Bright Studio on the native CPU T5 path. A pair of small, independent native transport orders ran 1.85× faster on two Oracle cores and produced the same merged linear image as sequential execution. The larger Studio attempt spent its 100-second budget in T5 path connection. The next trial should establish what Nodus can distribute on the PC, Modal, and Oracle before committing a large exposure budget.

## Oracle receipts

| Trial | Result |
|---|---|
| Bright Studio front camera, 4×4, fixed three-band transport | 24.64 s end to end, 444,180 KiB peak RSS, 16 of 16 lit pixels, one T5 completion, zero connection overflow |
| Same camera and scene, 32×32 | Timeout exit 124 after 100.01 s, 444,216 KiB peak RSS, last T5 progress 278 of 2,942 camera vertices, no image |
| Existing `direct` transport scene, two seed orders, 16×16 each | 8.21 s sequential on one core, 4.45 s concurrent on two cores, no overflow in either order |
| Weighted merge, seeds 1 and 2 | Bit-identical linear arrays across schedules, relative L2 0, summed exposure 0.13900729869527595 |

The Studio trial used the `lit-plant-house/game` package, the placed analytical thin-lens front camera, full authored lamp levels, seed 42 and two bounces, without a staged subject. The prepared scene had 228,474 triangles, eight emitter groups and 16,800 emitter roots. The completed image used 48 sensor roots. At 32×32, T5 reported 2,942 camera vertices and 40,867 light vertices, roughly 120 million candidate pairs before rejection. That makes this full-scene CPU connection pass a poor unit for the first large trial.

The seed trial used `transport-parity-order-v1`, `native-cpu`, the same scene digest and per-order budget for both seeds, 256 emitter samples, three aperture samples, two bounces, and a 30 s engine budget. The concurrent run pinned one job to core 2 and one to core 3. Both jobs were lowest priority. This measured local process concurrency and seed reduction. Nodus did not schedule those orders over a link. The seed trial used a small calibration scene and its throughput is specific to that workload.

The fixed:3 native lane uses CPU BVH intersection, optical refinement and material transport, then native T5 bidirectional connection and film accumulation. The staged source uses float64 triangle coordinates, normals, frequencies and ray directions, float32 material/geometry records and 12-column emitter roots, int32 material and emitter indices, uint32 packed geometry flags, and complex128 band amplitudes at native ray submission. The native camera returns a linear three-channel sensor image. The portable parity product uses float64 linear RGB, a weight and JSON metadata. These trials did not qualify T4 wave work, compound camera optics, VCM, or the jade medium on ARM.

### Reproducing the ARM trial

- Spectral Analyzer source `1b97e3cc52ffddb56efad8b3b663e473f0b4a0a2`. The Turing House camera launcher was read from `c51f7592d:examples/meowdoku/house_camera_exposure.py`. The configured Release build used GNU C++ 13.3, Eigen, OpenMP, pybind11 2.11.1 and system OpenGL linkage. Transport ran on CPU. The native module SHA-256 was `75488c5fdfff153d872ec0bd86c38a9261916d59d0c033a4e87b54803ee1389c`.
- The user-owned Oracle scratch directory is `~/spectral-arm-trials.P8VvNCx7`. Dependencies were unpacked there. Use CPython 3.12 and put `wheel-deps`, `deps/usr/lib/python3/dist-packages` and `spectral` on `PYTHONPATH` in that order, and `deps/usr/lib/aarch64-linux-gnu` on `LD_LIBRARY_PATH`. Resolve these paths from the scratch directory. The extracted NumPy 2.3.5 and SciPy 1.16.3 wheels take precedence over Ubuntu NumPy 1.26, which lacks `np.trapezoid`. The calibration path also needs the tracked `presets/emitters` data.
- Studio launch from the scratch directory, with `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1`.

  ```bash
  timeout -k 5 90 nice -n 19 ionice -c 3 taskset -c 3 \
    python3 house_camera_exposure.py package photo_studio/studio_camera \
      results/front-4.png --spectral spectral --resolution 4 --full-lamps
  ```

- The PC has the build log, both Studio logs, the native seed runner, the sequential and parallel order log, both merged arrays and the 4×4 PNG under `F:/scratch/spectral-arm-trials-20261227`. The staged package geometry digest begins `3cf0d5218d8e1c15`, and its property text digest begins `e724455cf21c004e`. The remote scratch directory was 610 MB. Trial processes exited. No Nodus instance or live service was started or changed. Keep this scratch directory for continuation until the owner approves removal.
- Reusable inputs are `results/native-cpu-order-1.json` and `results/native-cpu-order-2.json` in that local directory. Their order IDs were checked against the completed `results/seq-1.json` and `results/seq-2.json` products. Use them for the first linked receipt, then author one shared bunny manifest.

  ```bash
  timeout -k 5 40 nice -n 19 ionice -c 3 taskset -c 3 \
    python3 -m camera_designer.studio_transport_parity \
      results/native-cpu-order-1.json results/native-cpu-order-1-replay.npz
  ```

  This is the standalone order consumer beneath `run_order`. Seed 1 finished in 3.45 engine seconds with linear sum 0.1402715778149144 and all overflow counters zero. It has a local product receipt. The remaining boundary is an authorized Nodus worker that registers the existing consumer, receives its whole order on a verified cable and returns its product with the worker identity. The `studio.product` dispatcher accepts a trusted scene-builder callback. Its existing photo service binds its own builder, and the ordinary Oracle law and rows offers have no registered Spectral whole-order consumer in the evidence reviewed.

## Shared camera and renderer choices

The [linear HDR denoising and selective sampling note](studio-linear-hdr-denoising-and-sampling.md) records the Woodland display finish, the proposed sensor-statistics handoff to the HDR rack, and the adaptive-sampling acceptance run for glass and caustics.

The rack agent's live candidate exercised the Photo Desk shutter, the placed camera, the **Marble Studio GPU** renderer and the album. The saved fixed:3 reference took 30.078 s with 2,949,120 sensor sites and 623,648 forward ray jobs. Its album pixels matched the GPU worker PNG. The earlier CPU exposure-card run used a disposable canvas. The Oracle run used the standalone House camera command. Neither is a receipt for the live rack dispatching CPU work remotely.

Spectral's transport work orders already express renderer selection and split same-engine orders by independent seed. Their reducer requires one scene digest, one engine, one budget and distinct seeds. The Studio GLSL route has a fixed sensor seed in this interface. The native GPU route has geometry restrictions, and GPU VCM is a separate estimator. Pair the existing **native CPU** and **native GPU connections-only** lanes on one supported fixed:3 analytical-lens scene for the closest parity check. The rack's **Studio GLSL** result is a useful additional comparison and fallback for the hero still. Compare linear outputs with existing calibration checks and report normalization and sampling. Normalize for display after reduction. [Transport order implementation](https://github.com/sangderenard/spectral-analyzer/blob/1b97e3cc52ffddb56efad8b3b663e473f0b4a0a2/camera_designer/studio_transport_parity.py)

Use one camera and rack interface with an engine choice at capture. Retain the same scene revision, optics, shutter ticket, state and linear receipt conventions across choices. Prove the shared optical subset before relying on the partial-transmission jade scene for parity. The present evidence does not establish that all engines support the same jade medium semantics.

## Proposed trial and final image

Start with the **Bright Studio Stanford bunny**. Turing tracks the attributed OBJ at `examples/meowdoku/web/stanford-bunny.obj`. The Studio material catalog declares `stone_jade` with transmission 0.17 and IOR 1.61. Carry that record through the existing material path and check its native lowering and actual transmission on a small crop through the thinner parts of the geometry. Preserve the selected material revision. Use the real Studio stand and light groups with a back or rim light to make the transmitted light visible. The dawn aerial remains an alternative. It adds sky transport and a larger scene to the compatibility test.

1. **Freeze one manifest.** Pin the Nodus, Turing and Spectral revisions, scene digest, mesh and material digests, camera pose and optics, light state, fixed:3 basis, sensor dimensions, linear product convention, seeds and per-order budgets. Record capability and rejection reasons by engine and host. The coordinator owns the manifest and the authorized Meowdoku graph connection for every trial instance, including isolated hosts. Keep keys in their existing credential files. Stop before launch if the authorized connection cannot be configured.
2. **Prove the link before the picture.** Send known small native seed orders through the existing Nodus job path. Require an accepted, identified result from the local PC, Modal and Oracle. Use the same `native-cpu` order on all three as the common lane if Modal's GPU cannot take the equivalent work. Use a local run to check linear product shape, finiteness, overflow, scene and order hashes, and the accepted seed set. Then exercise bounded retry on a disposable loan and verify one commit for that seed.
3. **Qualify CPU and GPU on matched inputs.** Use the small supported calibration scene and repository calibration criteria before trying the bunny. Confirm Modal's actual GPU device and the required backend from the Modal lane's receipts. Test native GPU vs CPU on corresponding inputs, retain their images and report separate normalization, overflow and residuals. Keep products from different engines separate because the existing reducer admits siblings from one engine. Label multi-host CPU throughput and single-backend GPU speed separately.
4. **Scale with bounded orders.** Stage the immutable scene once per admitted host if the existing transfer path supports it and verify its digest on receipt. Measure cold staging and warm reuse, measured worker compute, return and reduction, end-to-end wall time, peak RAM or VRAM, retries and Modal spend. Compare a fixed seed set on the PC alone with the same set dispatched through Nodus. Repeat on a small bunny crop before increasing resolution. Whole seeded orders distribute independent samples, but repeating a full sensor sweep and T5 connection per seed does not make a single oversized exposure fit Oracle. Existing retained intersection chunks apply to intersection output. Sending independently mergeable T5 work needs its own demonstrated partition and ownership contract.
5. **Finish the still.** Aim for a 1024-pixel-class image first and extend exposure by accumulating distinct completed seed products under the admitted engine and budget. Record any larger target once the crop tells us the projected cost and time. Keep a linear HDR or NPZ master, a display PNG and receipts showing which hosts did work. If the measured CPU limit rules out the full frame, keep the distributed native result as a labeled crop and finish the full still on a verified GPU lane. Report both deliverables and where each actually ran.

The existing Studio contract qualification demonstrated disjoint sample ranges and one commit after a retry. The December 24 worker handoff recorded Oracle's ordinary UDP link, law cable `work`, and rows cable `rowwork`. It recorded a 93 ms round trip for Modal's small `light_sum` job. Those receipts establish the links and earlier workload boundaries. This trial still needs to connect the existing render-order callback to a verified job admission path, establish actual scene transfer and residency, and receive a rendered contribution carrying each host's identity. The Oracle trials added no protocol, scheduler or deployment. Dispatch on ports, return immediately and collect receipts on normal graph ticks. [Contract qualification](https://github.com/sangderenard/nodus/blob/nogodsnomasters/docs/STUDIO_NATIVE_JOB_POOL_QUALIFICATION_2026-11-09.md) · [Worker handoff](modal-worker.md)

## Coordination

| Chat | Responsibility |
|---|---|
| Improve House Timing Tuner Search | Coordinator. Own the frozen scene, approved links and spend limits, PC baseline, run order and comparison, and the final image and receipt. |
| Measure Oracle ARM timing | Oracle. Reuse the scratch build, qualify accepted linked CPU orders, measure ARM behavior and stop only trial processes. |
| Review modal-worker handoff | Modal. Record actual GPU/backend qualification and costs, name the worker launch and artifacts, then take the coordinator's manifest and trial slot. |
| Research Ray Tracing Nodus Wiring | Existing rack reference. The shutter and album receipt, plus current scene and camera integration, are the starting point for the hero-image authoring. |

The coordinator should send the same manifest and acceptance checks directly to the Oracle and Modal chats and ask each for a receipt against it. Keep the live house and current lay outside the trial unless the owner separately requests deployment.

The Modal continuation is available in the primary workspace at `engine_toy/bulletin/crossover-to-codex-2026-12-25/modal-render-trial-2026-12-27.md`. Its earlier GPU check exposed CUDA hardware and only software OpenGL/Vulkan. Start the cross-host check with the two measured 16×16 orders above, then scale the crop with receipts from all three hosts.
