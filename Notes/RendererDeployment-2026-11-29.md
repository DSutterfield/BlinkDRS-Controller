# Controlled renderer deployment — November 29, 2026

**Deployed and verified: Controller C1.2.128 / PC helper H1.0.56.** Windows W1.1.77 (2026-11-23) unchanged; controller/helper dated 2026-11-29. Three PC slots running. Pi standby supervisor running in standby with no fallback model. Automatic zoom, shadow adjustment and 35931 recovery fallback remain OFF. Committed afterward with the November 29 checkpoint; no source edits beyond the previously tested bundle.

## Bundle and rollback

Exact tested source: 162 pins, release ZIP SHA256 bf3ce056cfb4ac45f3e6aa797fcfbdcd4278e79a2c7b45f1bce0a2c7bd7afde5. All source hashes and syntax verified before cutover; installed PC/Pi and repository hashes match afterward. Thirteen PC helper runtime files changed; other installed source files already matched. Existing model assets, CPU runtime, renderer and Windows app were verified and retained. Tested package passed 164 regressions and the full real three-slot Windows/Pi load check; no new runtime changes during deployment.

Fresh Windows rollback: backup-windows (13 changed original files plus enabled H53 configuration), every saved hash verified against original manifest. Pi backup: 162 source files, original helper configuration, standby policy/code/unit, and consistent SQLite snapshot 1471692800 bytes. SQLite quick_check OK, SHA256 048ac3e756a0a47fe65a6a4b230cbc3193d990bf30cd60638e0a92ba3374fde5. The backup's integrity scan completed before cutover. Never restore that catalog over later reviews. Source rollback scripts retain current human data and restore only previous source/configuration/overrides.

Pi backup directory: /home/dan/BlinkDVR/.deployment-checks/deploy-renderer-20261129/backup-pi. Local backup: work/deploy-renderer-20261129/backup-windows. No rollback was necessary.

## Cutover and preservation

Preflight healthy C125/H53, Cloud reachable, no active Live View/manual recording, three PC slots and idle standby. Paused new claims, stopped only idle standby, allowed existing jobs to finish, then stopped the drained PC helper supervisor. Immediate guard verified no active leases or old RPCs and idle recording. Controller/identity services restarted only after those guards. Cloud-side recording continued independently, and intake resumed on startup.

Protected confirmed detections, original evidence/JPEGs and views, identities, samples/reference photos, holdouts/exclusions, Unknown Motion and clip reviews matched byte-derived digests before/after file replacement. No catalog restoration, deletion of user recordings, historical requeue or live human identity assignment. Original Windows review app PID5864 left open; no Windows app binary replacement or user restart required.

Controller C128 healthy at approximately **9:05 AM CST**. New H56 normal supervisor brought all three models Ready before releasing claims. Three PC slots resumed work; Pi standby restored after PC work resumed. New unit override pins the exact updated standby policy, with fallback code unchanged.

Final live supervisor 15576, workers 8208, 4060, 8644. DVR975330 / identity975416 / standby975739 all active, NRestarts0. Standby state is standby, model_process_started=false. PC/Pi configuration and service environment checks show excluded flags0, enabled max_slots3 and 162 matching source pins. No background private test remained running.

## Reviews and path completion after deployment

Deployed handlers were used with six isolated copied catalogs and their original validated evidence. Three actual Windows Confirm/Change clicks finished 263320183's Dog5, Dog6 and Cat4 paths (15 animal crops), leaving Person entries unconfirmed. Eleven remaining copied assignments used the same native review API. One confirmation finishes all members of the intended animal; other rows/JPEGs remain unchanged and accepted paths invoke zero rescoring. Explicit Review Clip on the two copies containing pending Person entries tested clip completion independently.

| Copied control | Animal crops | Confirmations |
|---|---:|---:|
| 263320183 | 15 | 3 |
| 263300005 | 3 | 1 |
| 263300050 | 6 | 3 |
| 263140319 | 8 | 2 |
| 263120406 | 3 | 2 |
| 263120407 | 5 | 3 |

**40 crops → 14 confirmations, saving 26 (65%).** No animals mixed, extra background animal card, original JPEG change or scoring restart in these controls. This is a deployed confirmation-handler check against validated copied evidence; it is not a new six-clip inference benchmark or proof every automatic name is correct.

Copied W77 playback of 263320183 reached Finished at15s, kept review pending until review completed, and retained stable reviewed animal labels after closing the identity dialog. Clip list order and completion flags remained stable. About visibly showed W77/date2026-11-23, C128/date2026-11-29. Existing live confirmed labels in263300044 and263300043 were stable on repeated read-only API fetches. Private copied app, tunnel and review API stopped afterward; live review app untouched.

## Recording and normal analysis

Natural **Water Bowl263330053** captured **9:05:13 AM CST**, after recorded cutover readiness. Imported original 1928950 bytes is present. Native video range request returned206 with valid MP4 content; accessing playback did not clear review state. The recording was queued at the initial intake check; this report does not claim its individual analysis had completed.

Updated normal helper result accepted: **263330048**. Slot2 accepted263330048 in377.8s, without retry/duplicate. Its source had one corrupt final frame; the already-tested verified-prefix decoder handling preserved the original and completed successfully. Other updated slots continue normal work; no new failed-analysis entries after cutover. Final snapshot: {'done': 6011, 'failed': 49, 'queued': 5, 'running': 3}. The49 failed entries predate cutover and were not requeued. New motion continues arriving, so remaining queued/running jobs are normal work, not a claim that the backlog is empty.

The earlier offline paired load test used26.35% less elapsed time and20.63% less total private PC CPU. That was one load pair, not a sustained throughput estimate. Normal deployment checks establish healthy operation; compare overnight queue/throughput/CPU and linked-card quality after continued review before making a sustained-gain claim.

## Next checkpoint

Leave three PC slots and Pi standby running; three excluded features off. Dan can continue reviewing. Next check Cloud intake, backlog, new failures and path cards under the deployed C128/H56. Commit only when requested. No historical clip retry or direct-capture feature activation was part of this deployment.

Evidence: work/deploy-renderer-20261129/evidence, pi-final; repository experiments/deploy-renderer-20261129. Metadata only is archived with the report; media, galleries, credentials and backup catalog contents remain outside repository evidence.
