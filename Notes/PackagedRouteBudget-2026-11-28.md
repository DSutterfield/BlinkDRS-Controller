# Packaged route-budget check — November 28, 2026

PASS, isolated only. Candidate C1.2.125 / H1.0.53; unchanged Windows package W1.1.77. All 162 source hashes and syntax verified; 18 Windows assets byte-matched the installed package. Pi standby source, model assets, renderer and tamper checks passed without starting a standby model. Three isolated H1.0.53 models reached Ready in 32.04 seconds, claimed no live jobs, and stopped cleanly.

## Review result

263320183 produced three separate animal cards: light Dog 5 crops, dark Dog 7, Cat 4. Three actual Confirm / Change clicks in the full copied Windows application confirmed all 16 animal crops, with no change to any other path or JPEG. Unknown Dog/Cat were deliberately confirmed; this tests path identity conservation and typing, not named recognition accuracy. Three separate Person crops remained unconfirmed and pending. Playback ran uninterrupted to Finished (15 seconds) and did not clear review pending. Confirmed animal labels remained stable on closing the identity window and playback; order remained stable. About displayed W1.1.77 (2026-11-23), C1.2.125 (2026-11-28).

Older copied controls 263140319, 263120406, 263120407, 263300005 and 263300050 passed 11 native HTTP path confirmations. Across six clips, 14 confirmations finished 14 animal paths with zero mixed animals, other-path changes, original JPEG changes, or prepare_detections calls. Original 40 animal crops require 14 confirmations: 26 saved. The candidate additionally retains three recovered real dog crops (43 final animal crops total). Explicit Review Clip was tested separately for the two clips with Person rows; it changed no detection rows.

## Native controller transfer and load

A separate full-gallery copy of 263320183 passed normal Coordinator claim/export/commit, source pixel and membership validation in 148.15 seconds under CPUQuota150%, Nice19, memory3G; repeated commit was idempotent. Exact detection source-key groups, types and original JPEG hashes matched the packaged UI catalogs. This used previously captured fresh detector evidence and reran source validation/association; it is not a fresh neural inference benchmark or sustained three-slot throughput benchmark.

24 health-plus-sync polls passed during the test; maximum combined response 0.579 seconds. 220 private HTTP requests, zero client fault reports. Initial test-copy UI sync failed because the compact copied catalogs retained triggers but lacked their singleton state; only private fixture state was initialized and the UI refreshed successfully. The pinned source renderer has no JPEG output muxer; test thumbnails used the existing OpenCV decoder instead. Neither harness correction changed product source.

## Live invariants and cleanup

Live stays C1.2.124 / H1.0.52 / W1.1.77, commit 9fae2bdb5157463a1b4ffa18b0d710bebe690e98. Windows config and all162 live source pins unchanged. Supervisor12656, workers18480/10132/17044 unchanged and alive. Pi DVR768878, identity768896, standby769246 active with NRestarts0. Automatic zoom, shadow adjustment, and motion recovery fallback remain OFF. Cloud reachable, archive/catalog available, poll succeeded during the test. No deployment, live requeue, live service restart, or commit. Original catalogs and human reviews untouched. All private app, tunnel, API, validation and startup processes stopped; private helper config disabled. Existing user review window left open.

Functional regressions from the preceding fix task: 110 passed. Only release stamps added for this package, no subsequent functional source changes. Next: final bundle and rollback backup verification before a controlled deployment, if authorized. Preserve later human reviews; never restore private test databases over production.
