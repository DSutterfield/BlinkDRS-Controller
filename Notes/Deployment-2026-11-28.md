# Controlled deployment — November 28, 2026

Controller C1.2.124 and PC helper H1.0.52 deployed; Windows remains W1.1.77. Three PC slots retained. Automatic zoom, shadow adjustment and recovery fallback OFF. Pi standby remains active/idle without its model loaded. No commit or historical failed-job requeue.

## Verified before cutover

All 162 tested source hashes match the candidate repository and installed assets were verified: model, renderer and vendor. Six helper-source files changed. Exact rollback source/config preserved on both platforms; Pi backup includes all 162 modules and previous standby policy/unit definition. Consistent catalog snapshot: 1,435,521,024 bytes, SQLite quick_check ok, SHA256 1e6d8a143ed845007a4658787fc7c7596b97d815c59e4a09536cc9fbe6b0a8e6. Catalog backup is a safety copy: never restore over later human reviews.

## Cutover and verification

New claims paused; idle standby stopped; lease/RPC and active recording/Live View guards passed. Helper shutdown safely returned one unfinished old job, which was retried normally. Protected human reviews, confirmed crops, profiles, samples, holdouts and exclusions unchanged across the controller file switch. New service drop-ins enforce the three excluded features OFF and preserve Cat path support. Controller returned healthy with correct version/date.

All three updated PC models reached Ready. Supervisor12656; slots18480,10132,17044. Matching source pins, assets and flags rechecked before claims resumed. Pi standby restarted after PC claims were visible, preventing unnecessary competing Pi analysis. Normal clips263320213 and263320214 accepted successfully by slots1 and3; no new failures observed. Slot2 is ready/idle rather than being assigned artificial work.

Installed source passed seven separate copied controls:263310261,263140319,263320020,263120406,263120407,263300005,263300050. 51 final animal/uncertain crops ->14 confirmations, each finishing exactly one intended animal path, without changing another animal or any original JPEG. Scoring did not restart. Four separate Person crops in263120406 were untouched by Cat confirmations and a separate Review Clip action completed that copied clip. No live review writes. The original/native47 crops ->14 confirmations saves33 (70%); four added real dark-cat views require no extra card. This is deployed-handler verification of prior published evidence, not new fresh inference for all seven controls.

Live About screen verified Windows1.1.77/date2026-11-23 and Controller1.2.124/date2026-11-28. Live Recorded Clips refresh passed after a transient restart-period timeout; confirmed labels stable on repeated native reads of263300044 and263300043. The historical failed263310261 remains failed in the live catalog until separately retried; no old human work replaced with copied results. Type263320020 remains genuinely uncertain on the copy.

Natural Back Door recording 263320215, captured November28 at3:45:20PM CST after cutover, downloaded successfully (1,008,976 bytes). Its native video range endpoint passed, full4-second playback finished in the live Windows app, and review-pending remained set afterward. It is undergoing normal analysis; two other post-update jobs already completed successfully. This natural event superseded the optional Front Door walk request; no walk is needed. Cloud polling remains healthy. Private copied-review API stopped. No Back Door live-view troubleshooting requested or performed.

## Follow-up

Final health, source pins, helper startup, standby, excluded flags, recording and copied review checks PASS. Commit only if Dan requests it, and resume offline whole-clip CPU work on263310107/263310105 separately. Historical failed clips were not bulk-requeued.

Evidence: evidence/bundle-verified.json, windows-installed.json, helpers-restarted.json, models-ready.json, local-postflight.json, windows-ui.json; evidence/pi-final/evidence/rollback-verified.json, protected-cutover.json, pi-deployed.json, postflight.json, FINAL.json, new-recording.json; evidence/pi-final/postreview/evidence/quality.json and packaged-confirmations.json. Full rollback remains on Pi under /home/dan/BlinkDVR/.deployment-checks/deploy-repairs-20261128/backup-pi and locally under backup-windows.
