# What supply chain and manufacturing practice says to the graph-network row (2026-12-25)

Read (web pages, through a reader that sometimes summarised the tail of a page):
- OPerA, ar5iv 2204.10662: per event, waiting = start - last input; service = finish - start; synchronisation = last input - first input; flow = finish - first input.
- Dynamic bottlenecks, ar5iv 2306.16120: a station is working, starved or blocked; bottleneck = longest working without a break. Simulated line only.
- Kingman, Wikipedia: wait ~ rho/(1-rho) x (ca^2+cs^2)/2 x service time. One server, best near saturation.
- Ford risk, news.mit.edu 2013: nodes removed one at a time; impact unrelated to spend; ~61% of tier-1 firms no loss, ~2% very large.
- Learning to Dispatch, ar5iv 2010.12367: order arcs and shared-machine arcs kept apart; a computed completion bound is a node feature; 17.7% from the solver on 6x6, 29.2% on 30x20, simple rule 29.2% and 44.7%.
- SupplyGraph, arXiv 2411.08550 and 2408.14501: same small data set, so not independent. Forecast error ~8-9% lower in the first, ~26% (test MSE) in the second, untuned.
Seen only in search summaries: Factory Physics critical WIP, drum-buffer-rope, SCOR, ISO 22400, bullwhip, guaranteed-service inventory. Several pages failed to open.

For the row: Nodus gives totals per table and cable. Practice needs, per run: first input, last input, start, finish; squares for spread; why a table is idle (starved, blocked, waiting for its clock, waiting for a core).
