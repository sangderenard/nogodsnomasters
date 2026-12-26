# Modal worker, evening of 2026-12-24

Branch `claude/modal-worker` (Nodus), on top of `d50c749`. Not pushed. The checkout connector answers but refuses every
git call ("F:/nogodsnomasters/nodus is owned by ...": the service's account is not the folder's owner since the drive
switch), so these were committed with git in the branch folder.

- `50c723c` app: `--view`, `--jobs-cable`, `NODUS_MODAL_LAWS`, `::row --source`, `join` exits 1 when a link asked for never links.
- `c5d19ce` base link code: `nodus_headless_renew_link_udp_dialer`, the UDP equal of `nodus_headless_renew_link_dialer`; the
  console's `link_renew` takes `id, link_id, key, expires_at` as well as the two tickets. Only for a link that was opened
  with a bare rendezvous, and only once it is closed or failed. Test: `link_hub_test` part 8 (needs a broker).
- `a1eca82` app: redial. The worker asks on a Modal queue; the running `join` on this PC issues the next rendezvous. The key
  is never sent. A worker stays joined only while its `join` command runs. `::tests` runs link_udp_test, link_canvas_test,
  link_hub_test (real router and broker inside the container, key made there) and kit_test.

## Rows of the tensor library, as `tools/house_build/build_compute.cpp` lays them (for the main session to confirm)

| Part | Row (module_library/source/tools) | Where it is laid |
|---|---|---|
| Tensor mint, lends the U64[8,10] containers | `tensor_mint.cpp` | "Tensor mint" board |
| The library | `tensor_state_library.cpp` | library board, no archive configured |
| The library with the archive in it | `archive_library_session.cpp` | library board, archive configured |
| CPU worker, runs a compiled law | `cpu_fabric_dispatch.cpp` | `nodus.volunteer.work.cpu` board |
| GPU worker's work row | `gpu_work_row.cpp` | `nodus.volunteer.work` board |
| The job inside it (Vulkan) | `gpu_shader_job.cpp` | in `gpu_work_row` |

Also in a GPU work row, but graphics, not tensor library: `house/phong_raster.cpp`, `archive_gl_replay_job.cpp`.

## Results (all on Modal, CPU)

- `1316483` built; link_udp_test, link_canvas_test, link_hub_test, kit_test: 0 failures. Renewed link and its cable back in 1.03 s
  (again 1.08 s). `2bf3a9e` runs the four tests side by side (2 min 27 s, image already built).
- All six rows of the table above build with `nodus_row_build` at `a1eca82` (3.7 to 42 s each). None was run; no operation answered.
- `abstract_tensor_add.py` at `a1eca82`: `CMake Error: CMake can not determine linker language for target: abstract_tensor_add` /
  `CMake Error: Cannot determine link language for target "abstract_tensor_add".` The same for `_nodus_studio_sampled_visibility.py`.
  `nodus_row_build` takes C++ sources (its usage line says `<source.cpp>`) and hands the .py to CMake as the only source.
- `join` at a prefix nobody hosts: exit 1, "not joined: link home never linked".

## The UDP broker hears nothing from outside this PC (19:47)

A datagram to 47710 sent on this PC by loopback or LAN address is counted by the broker; one to the public address is not, and
neither Modal's workers nor the throwaway home end reached it (0 hellos in 13 minutes, house links included). The router's
inbound firewall rules name `C:\dev\Powershell\nodus\build-router\Release\udp_router.exe`; that folder has been a junction to
`F:\nogodsnomasters` since the drive switch, so the rules may no longer match the program. Not proven: the router's
real path could not be read (access denied). The rules for `srv\python\python.exe` (TCP 8766, mail 47625) name the old path too.

## Found in passing, not changed

`nodus_headless_close_link` says a link opened again by the same name starts its stopped tables. `link_table` does not unpause
them; only the kits do it, by hand (`nodus_headless_kits.inl`, after "A root closed before").

## 21:17 to 21:21: law orders, the law cable, redial
- House restart 20:58:41: the worker had ended at 20:55, so nothing redialled. At 20:05:39 the house listed no peer at all for 3 s (Oracle too): the listing, not the link.
- New house, worker with `--jobs-cable modalwork` (branch `cf54ba8`): listed 21:19:30 with 21 tables, `link jobs` and `link jobs worker` among them. Stopped 21:21.
- The house has nothing wired to `modalwork.send`, so no law order went over that cable itself.
- Law orders were checked with the built `nodus_work_time` on a link of its own (prefix `nodus-lawtime`, cable `time`), same worker code and image: `light_sum` (id 1001), every answer compared with the same law run on this PC (relative 1e-9).
  - first link: 0.3 s; 230 orders, 0 wrong; one at a time 93 ms there and back; 8 at once 72 a second.
  - the tool ended, so the worker lost its home side; it was given the next rendezvous and linked again in 9.8 s; 430 more orders, 0 wrong; 32 at once 66 a second.
  - the law takes 4.4 ms on this PC and 10 to 20 ms on the 2-core container, so this law is not worth sending to Modal.
- `nodus_work_time` needs the full Windows path of the law library, and python311.dll on PATH.
- Still open: redial across a real house restart; an order sent by the house itself.
