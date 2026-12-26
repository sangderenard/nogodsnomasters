# Which workers each program may go to, and what each scores

> 2026-12-25: this table is how the library scored before `tensor-levels-batch-score.patch`; faults 1 to 3 are fixed by it.

Read from the code at Nodus `7a70eb3` and from the package `studio-game/lit-nn-service-circulation-house/game`.
Nothing here was measured on a running house. For the owner to point at the choice that looked wrong.

A *program* is one kind of job. A *candidate* is a worker the library may give it to. The library picks the candidate
with the lowest score. Card numbers are the package's device numbers 0, 1, 2; which card is which was not checked.

| Program | Candidates, in the order they are looked at | How it is chosen | Who orders it |
|---|---|---|---|
| Live frame | card 0 only | no choice | Phong board, `order_0` |
| Slime picture | card 0 only | no choice | Phong board |
| Texture image | card 0 only | no choice | Phong board |
| Panorama | card 0 only | no choice | Phong board |
| Spring law (program 1) | cards 0, 1, 2, then the CPU | lowest score | no sender found in the house builder; open ports `order_3` and up |
| Ray hit test | cards 0, 1, 2 | lowest score | the light board passes on what arrives at `light_ray_in`; no sender to that port found |
| Archive replay | cards 0, 1, 2 | lowest score | the archive's own ports |
| Browser preview | the browser worker only | no choice; waits until it is connected | the archive's browser port |

Card 0 for the four Phong programs is simply the first graphics board in the package (`phong_settings` in
`tools/house_build/build_compute.cpp`), not the fastest one.

## The score

`(orders already out at that worker + 1) x (its average time for this program at this size + 1 ns)`.
The average is over its newest 8 answers. A tie goes to the worker listed first.

At the start nobody has an average, so for spring, ray and archive every candidate scores 1 and card 0 gets the first
order. With one order out it scores 2, so the next goes to card 1, then card 2, then (spring only) the CPU.

## What is wrong with it

1. A worker that has not answered yet scores only its count of orders: 1, 2, 3 and so on. A worker that answered in
   1 ms scores 1,000,001. So one that has never answered takes every order until its first answer, however slow it is.
2. The average already includes the time spent waiting behind other orders, and is then multiplied by the orders
   out. Waiting is counted twice, so a busy fast worker looks worse than it is.
3. A worker once measured slow keeps that average until it is picked again, which may be never.
4. Measurements are kept per exact job size. Every new size starts from nothing, and so meets fault 1 again.
5. Archive replay ties go to card 0, the card that draws the live frame.

The law-worker path already avoids 1 and 2. It still has 3.

## Recommended

- Use the law path's score for batch workers too: time alone plus time per order ahead, a limit on orders to a worker
  that has not answered (`Route` number 1, default 1), and the per-worker lean.
- One more `Route` number, "look again": after that many orders in a row have passed over a worker, or have been cut
  below the full level, one is sent the other way to measure again. 0 turns it off. Suggested start: 64.
- Give the four Phong programs more than one candidate only once another card's work row can draw them; today only
  card 0 holds the raster row.

## Why orders may not return to the full level after a budget cut (read, not tested)

The time budget compares the budget with the worker's own newest answers at the full level. If orders were cut because
many were out, the estimate falls as they come back and orders do leave whole again. If they were cut because the
worker itself was slow, no whole order is sent any more, so the full-level answers never change and orders stay cut for
good. "Look again" above is the fix. My commit message on `cb4df9a` says orders always return; that is wrong for the
second case. The present test only covers raising the budget.
