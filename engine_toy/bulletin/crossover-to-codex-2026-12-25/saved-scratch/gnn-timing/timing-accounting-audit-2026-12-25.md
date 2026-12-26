# Audit of Nodus's present timing accounts, 2026-12-25 (GNN and network timing session)
Read-only: code at nodus b44c266 and the live-page readings saved at 12:29-12:30. Nothing edited, built or run in Nodus.
Owner's rules: timing optional, never alters the graph's timing, able to withdraw fully; the new system runs on a test clone.

1. Overwritten packets are counted as read. EdgeTensorFifo::ensure_space_for_write moves readers past overwritten slots;
   edge_meter_feed (include/inl/table_abi_meta_feed.inl) counts that advance as `reads`. Saved reading, canvas 41 edge 9:
   19,883 written, 19,883 "read", 11,933 taken by the reader's runs, 7,953 dropped. Three wheels show every packet read, none taken.
   CORRECTED: waited() in graph_solver.h was not wrong. Total waiting over all packets that left, taken or overwritten,
   is the right average over all of them (Little). Only the name `reads` was wrong; it is not the wait of the taken ones alone. The header documents "slowest reader's advance".
2. No subscribed reader: min_reader_seq returns the write position, so all writes appear as reads (code only).
3. Per-table timing is switched on by house_load time_tables and by every graph report sample (observed.enable = true), and
   nothing but the UI toggle and tests switches it off. The edge meter does have a lease and ends itself.
4. A metered reading of a canvas held by a Free table stops that canvas's workers (PolicySuspension -> ThreadManager::stop
   joins them) and starts them again. Saved readings: 16.4 and 16.9 ms each, about one tick (17.2 ms).
5. A reseated wire's new FIFO restarts turns/several/left/found/taken from 0 while writes/reads carry on (code only).
