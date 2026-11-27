# Controlled deployment — November 27, 2026

Deployment and required verification passed. Controller **1.2.123** and helper **1.0.51** are live with **three PC slots**. Windows review app **1.1.77** remains open. Pi standby is active and idle, without a model process. Automatic zoom, shadow adjustment, and the motion-presence recovery fallback remain off.

The release fixes false failures for verified source scans with zero motion routes and validates generated full-resolution motion crops against their exact producer format. Native previews retain their own exact checks. Source, crop, reference, membership, and tamper checks remain intact.

All **162 source pins**, model, renderer, and vendor checks passed. Only animal_review_routes.py, pc_helper_route_transfer.py, release_info.py, and pc_helper_background.py changed. The actual Windows About screen showed C1.2.123 dated November 27 and W1.1.77 dated November 23.

Rollback source and configurations were verified on both machines. The consistent Pi catalog backup passed SQLite quick_check: 1,371,906,048 bytes, SHA256 a5078492f32ed3210d2e6e16c6c9284d06d6fb9b3e0ec67e05d65dc18ed61c8b. It is on SSD under /home/dan/BlinkDVR/.deployment-checks/deploy-analysis-20261127/backup-pi. Rollback restores files/configuration, never overwrites later reviews with that catalog copy. Protected human-review/profile/crop hashes matched during cutover.

New claims were paused while existing jobs finished. Old C122 job **263310105** exceeded the 15-minute drain window and was returned through the native release path, retaining its recording/helper evidence and attempt safeguards. After PC shutdown, only its orphaned validator was terminated. Recording-idle, no-leases, and no-old-RPC guards then passed. The controller became healthy at **11:40:04 AM CST**; all three H51 models reported Ready and normal claims resumed. The returned clip remains queued for a fresh attempt.

All three updated slots subsequently completed live jobs. Accepted clips included **263310108, 263310106, 263310109, 263310110, and 263310107**. No newly timestamped analysis failures appeared during final verification. The final snapshot was 29 queued, 3 running, and 56 older failed jobs. Older failures were preserved, not bulk-requeued.

Using installed source, private copies of **263140319** (two Dogs) and **263120406** (two Cats plus unrelated Person crops) passed independent membership checks. **11 animal crops required four confirmations**, exactly one per animal. Other animals and original JPEGs were unchanged; zero rescoring occurred. Four Person crops remained untouched, with separate Review Clip completing that copied clip. The private API was stopped. No real identities were confirmed by these tests.

Actual Windows verification: **263310051** retained Duke (Dog) through uninterrupted 30-second playback and closing. It showed six crops on one path, zero reviewed, and retained review pending. Natural Water Bowl recording **263310136**, captured **11:50:02 AM CST**, imported successfully; its 1,152,500-byte original matched catalog size, ranged playback passed, and the full four seconds played to Finished in Windows. Review pending remained set. It is queued for normal analysis; this is not a claim that analysis completed. Natural recordings **263310137** and **263310138** also arrived afterward.

The natural recording completed recording verification. Back Door is listed in oBa but its live view will not open; Dan asked to leave it alone. No additional Back Door test or walk is pending.

**Next offline performance case:** 263310107 completed successfully but took 1,204.6 seconds (about 20 minutes). Profile it and the long pre-update 263310105 with full reference galleries. No live limits or slot counts were altered to speed them up. These checks establish correctness/continuity, not sustained throughput gains.

Evidence is in deployment-evidence.zip, evidence/local-postflight.json, evidence/ui-check.json, and evidence/pi-final/evidence/FINAL.json. The four runtime files were reconciled into the controller repository without committing. Existing unrelated notes/experiments were preserved. Next steps: a guarded requeue of validated older failures when requested, and offline CPU profiling of the long cases.
