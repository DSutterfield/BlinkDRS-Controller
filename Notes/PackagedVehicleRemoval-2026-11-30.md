> Historical test stage. Superseded by the deployed November30 checkpoint; see Checkpoint-2026-11-30.md.

# Packaged Vehicle Type removal — November 30, 2026

Completed OFFLINE. No install/deploy/commit, live requeue, live catalog modification or service restart. Live three PC slots and Pi standby verified unchanged; automatic zoom, shadow adjustment and presence/recovery fallback remain OFF.

## Exact scope

Built separately from the installed C1.2.129/H1.0.57 source (170 verified pins), applying only the Vehicle subject removal delta, the generic preservation migration, and release stamps C1.2.133/H1.0.61, November 30. All untouched installed files remain byte-identical. Candidate has 169 pins: old add-Vehicle/add-Unknown migrations replaced by one generic migration. Windows W1.1.78 is the tested isolated publish. No unfinished C1.2.130–132 distant-animal recovery work is included. source-manifest.json, windows-manifest.json, scope-proof.json and tested-bundle.zip freeze this exact candidate. Deploy this scoped artifact, never the whole current development tree, if later authorized.

## Packaged app/controller checks

The real isolated Windows app opened through private settings and a fingerprint-pinned SSH tunnel to an isolated Pi API using the actual identity_api/catalog/clip_sync implementation from the scoped source. Cloud/device/analysis mutations were blocked. A copied real Blink recording, 263340103 (Pergola), retains trigger_type=vehicle and cv_detection_json=["vehicle"]. Its visible animal is a Cat. Both Recorded Clips and Playback displayed Vehicle as the trigger and Cat as the subject, before and after confirmation. Playback completed. The actual subject menu contains only Person, Cat, Dog, Unknown. The exact Windows assembly also passes automated checks of review/manual/inline crop selectors and actual Confirm routing for all four supported Types. Controller API rejects Vehicle assignment with HTTP422 and leaves rows unchanged. List and sync API still report Vehicle after review. About metadata W1.1.78/C1.2.133 with November 30 dates verified; no installed About-tab claim.

The Cat in 263340103 and Linus's four-crop jump in 263330207 were confirmed in the visible packaged GUI. To avoid disturbing the user's active desktop, the remaining two Dog paths from 263140319 were finished by invoking the exact packaged ClipIdentityWindow confirmation code in an unshown WPF integration host with a guard that permits only this private tunnel. Both actual HTTP confirmations ran through the isolated Pi controller. Do not claim visible two-Dog GUI playback was completed in this turn.

Four animal paths / 13 crops / exactly four actual confirmations (nine fewer than crop-by-crop review). All intended members confirmed, other animals and JPEGs unchanged, all review-pending flags cleared, prepare_detections called zero times. This reused copied detections; no fresh full animal inference or sustained throughput claim.

75 focused scoped-controller tests passed (Type removal, Unknown, learning, smart motion settings, helper queue/wire/tamper guards), zero failures/errors. Full historical catalog-copy migration also passes: 6,279 clips, 8,135 detections, 8,009 evidence JPEGs, 8,005 Type samples, 31 profiles, 76 legacy Vehicle rows retained as Type Unknown with archived original Type. Full row/blob hashes apart from intended Type normalization matched; foreign keys and triggers intact. Generic dependency, rollback, learning-veto and review-history guards pass.

The actual H1.0.61 supervisor started three isolated slots normally against a paused private root in ~20 seconds, Torch2/OpenCV3; all 169 source pins, existing model/renderer pins verified. No leases claimed, no live jobs touched. Startup first had a test-launcher library-path omission (Torch path replaced); corrected by preserving all installed library paths. Final independent startup passed, then all isolated workers were disabled and stopped. The desktop component host initially lacked a WPF synchronization context; its first Dog confirmation had already committed. The host was corrected, only the remaining pending path was submitted, and the Pi verified exactly one confirmation for each Dog (no duplicate confirmation). These harness issues do not remain product blockers.

## Preservation and cleanup

Live config and installed-source hashes match the saved baseline; installed source pins still170. PC supervisor20636/slots20728,20716,3588 remain running and unchanged. Pi DVR/identity/standby services active, standby idle with no model process; policy hash unchanged. Three excluded flags verified0. Private app, tunnel and supervisors closed; both private configs disabled; private API service stopped. Cleanup found zero owned survivors. No user windows manipulated after the test app was closed.

Prior unapproved recovery candidate regression/performance problems are not claimed fixed; they are excluded from this scoped bundle. This narrow packaged Type-removal check passed. Next step, only if authorized: verify an installation rollback backup and deploy this exact tested bundle with retired-module removal and migration backup, checking current app/recording activity first.

Evidence: evidence/{package.json,helper-startup.json,packaged-confirmations.json,trigger-reporting.json,api-rejection.json,cleanup.json,live-pc-after.json}; pi-evidence/{scoped-regressions.json,full-catalog-migration.json,final-focused-tests.json,live-preservation.json,http.jsonl}. Tested bundle and all copied fixtures retained. Pi root /home/dan/BlinkDVR/.deployment-checks/packaged-type-removal-20261130. No new dependency downloads.
