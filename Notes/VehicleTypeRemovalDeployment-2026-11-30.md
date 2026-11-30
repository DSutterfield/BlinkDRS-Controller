# Vehicle subject removal deployment â€” November 30, 2026

Authorized controlled deployment of the separately scoped tested bundle. Installed Windows W1.1.78, controller C1.2.133, helper H1.0.61, all dated November 30. The unfinished distant-animal recovery candidate in the development tree was excluded. The deployed scope is committed separately from the unfinished recovery work; paired commit IDs are retained in the workspace commit receipt.

## Bundle and rollback

Verified tested-bundle.zip SHA256 `136de7d853c5807de867bed7ec01502d9182b1b4f282f1e7a5a158007e96a44d` and transfer release.zip SHA256 `d51ed35d79c25821a89fbae4dd6de87416fe0824d69b473e7d1eda6053ab1d71`. All 169 installed controller/helper source pins and 18 Windows payload files match. Two obsolete subject migrations were retired explicitly. Existing model and renderer assets were retained, with their source tamper checks intact. The frozen scoped package has 75 passing focused tests and the prior packaged review/startup checks.

Windows affected files/configuration are retained in backup-windows with original hashes. Pi source/configuration/policy/unit definitions and the full catalog snapshot are retained under `/home/dan/BlinkDVR/.deployment-checks/deploy-type-removal-20261130/backup-pi`. Use `catalog-verified.sqlite`, SHA256 `61306d347dc0c787af5dffb3e34aabaa8edd288dee39680126cbca7b0ebee86e`, 1,575,698,432 bytes; the earlier incomplete catalog.sqlite is not a rollback backup. The verified copy passed full SQLite quick_check and foreign_key_check. Slow random disk verification was replaced with the identical checks on a byte-identical RAM copy; that temporary RAM file was removed. The private earlier verifier process was stopped only after successful replacement verification. Rollback schema restoration was rehearsed on a copy without overwriting later rows/reviews.

## Cutover and preservation

Paused only new claims, drained all leases, stopped the three PC helpers and Pi standby, installed the verified Windows payload, then stopped Pi identity/DVR only after checking Live View and recording/saving were idle. Migrated the installed catalog with automatic runtime/schema rollback available on failure. Restarted DVR/identity, loaded all three PC models, then resumed claims and standby. The lengthy storage reads affected this cutover duration; read-only sequential prefetch accelerated the protected-data comparison.

Before/after protected hashes matched across 14 tables, allowing only the intended legacy Vehicle-to-Unknown subject conversion. Preserved 6,478 clip rows, 19,909 detections, 19,820 evidence rows/JPEGs, 31 profiles, 5,564 identity samples, 66 profile photos, 23,939 track views, 7,970 path members and 3,250 review rows, together with exclusions and holdouts. Archived original Type metadata for 119 retired detection records. Identity IDs, human confirmations, original images and review completion were preserved. No recording files were deleted or reset.

## Post-install checks

Running controller About/health report C1.2.133 and November 30; actual installed Windows About component reports W1.1.78 and the running Pi release/date. The normal installed app was reopened by the user during verification; PID4616, responding, ProductVersion1.1.78. It was left undisturbed. No desktop screenshots or user-window interaction were needed for the copied review checks.

Actual installed ClipIdentityWindow confirmation code ran through a destination-guarded private tunnel to a copied-catalog Pi API importing the installed controller source. Four animal paths / 13 crops took exactly four confirmations: Cat in 263340103, Linus's four-crop Cat path in 263330207, and two separate Dog paths in 263140319. Every member confirmed, other animals/JPEGs unchanged, all pending flags cleared, zero identity rescoring and zero live identity writes. This reused saved detections; it is not a fresh full-inference or throughput benchmark. The unshown WPF integration host exercised the actual installed About/review code; do not describe it as visible live review playback.

Public installed clip list still reports `trigger_type=vehicle` and `cv_detection=["vehicle"]` for 263340103, subject Cat. The same trigger reporting remains after copied review. Installed API rejects a Vehicle subject assignment with HTTP422 and unchanged rows. Subject choices remain Person, Cat, Dog, Unknown. Blink Vehicle smart-motion settings/reporting remain supported.

Three PC slots running H1.0.61 (supervisor7404, slots5604/7336/4000), Torch2/OpenCV3, max_slots3; all nonrelease analysis settings match backup. Pi standby service active, state standby, no model process started; policy behavior unchanged apart from release pins. DVR/identity active with zero automatic restarts at checks. Cloud connected, successful polling and new Back Door clips 263340112/263340113 received after cutover. New recordings' helper completion is recorded separately in evidence/new-recordings.json.

Automatic Possible-ID zoom, shadow adjustment and motion-presence/recovery fallback remain OFF. Claims marker removed. Private copied-review API and owned tunnel stopped; copied-review host exited; no test worker remains enabled. Backups, exact tested bundle, deployment scripts and receipts retained. No live animal confirmations were made for testing.

Both tracked new Back Door clips, 263340112 and 263340113, reached done/accepted with the deployed helpers. The longer113 result spent additional time in active Pi validation before publication; it did not fail. Further new 263340114 and263340115 also completed. Final queued backlog0, with newer263340116/263340117 running normally. These completion checks do not assert visually verified individual counts for the new clips.

Evidence: evidence/{bundle-verified,preflight-backup,windows-installed,models-ready,final-pc,postreview-confirmations,app-started,cleanup-pc}.json; evidence/retained/pi/{protected-migration,pi-deployed,resumed,final-pi,rollback-rehearsal,cleanup,new-recordings}.json. Next work remains the separately isolated distant-animal recovery/performance candidate; it was not included in this release.
