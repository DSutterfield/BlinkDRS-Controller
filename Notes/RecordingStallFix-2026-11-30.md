# Recording stall fix — offline candidate, November 30, 2026

Implemented and tested on copied footage and private catalogs. **Not deployed or committed.** Live remains Windows 1.1.78 / Controller 1.2.133 / Helper 1.0.61. Three PC slots and Pi standby remain unchanged; automatic zoom, shadow adjustment and the 35931 recovery fallback remain OFF. No camera sessions, Blink Cloud queries, live requeues or live identity/review writes were made by the tests.

Candidate: Controller 1.2.134 and Windows 1.1.79, dated November 30. The helper itself is unchanged. Candidate starts from the exact 169-pin deployed controller baseline; 170 pins after adding recording_input.py. Only controller_api.py, live_recording.py, recording_input.py and release_info.py differ. Windows changes are limited to the version and recording/warning controls. Unfinished distant-animal recovery/typing work in the development tree is excluded.

## Result

The recorder no longer relies on FFmpeg's blocking ten-second TCP read. A cancellable asynchronous input pump reads the existing local recording relay and feeds FFmpeg over stdin. Stop closes that input immediately, so a silent upstream connection cannot hold Stop until a socket timeout. FFmpeg sees EOF and finalizes the received prefix in the background. The recording Stop API acknowledges finalization without waiting for probing, thumbnail generation or archive publication. Stop Live View also releases the recorder input before ordinary bridge cleanup.

Temporary starvation is reported after two seconds and may recover within a bounded 20-second grace. True EOF, unrecovered delivery timeout, connection failure, recorder backpressure, manual Stop and the safety limit have distinct end reasons. No camera reconnection is attempted. Input/probe buffers and gap details are bounded; reader cancellation also interrupts connection establishment or a blocked recorder drain. Recorder backpressure is measured separately from upstream read starvation rather than mislabeling local work as a camera gap.

Recording quality is saved in each new recording's existing JSON sidecar, including connection/first/last payload timings, input closure, gap intervals/count/longest gap, recovery status, media timestamp gaps, wall/media duration difference, Stop reason and warning. A read-only per-clip endpoint retrieves it; file/catalog reads run off the event loop. It rejects escaping metadata paths. Older clips without telemetry return unavailable, never a fabricated clean result.

Windows shows an active wait warning while keeping Stop available. Saved interruption warnings appear after finalization and when reopening the Recorded Live clip in Playback. These warnings have their own control and never replace subject labels or review state. Cloud motion clips make no quality request. Navigation and Close cancel stale requests; late responses cannot attach another clip's warning.

## Validation

Real candidate LiveRecorder/FFmpeg7.1.5 on the Pi, copied Water Bowl-derived video and private SQLite catalogs:

| Case | Result |
| --- | --- |
| Temporary 10.6-second delivery pause | Recovered within the same recording; one recovered gap reported, longest about 10.7 seconds; 20.105 wall seconds/20.105 saved in this buffered replay |
| Stop during the pause | Acknowledged in 0.000928 seconds; input closed immediately; valid prefix published with interruption and duration-shortfall warnings |
| Ten-second safety limit during the pause | Capture stopped at 10.002 seconds; input closed in 0.001 seconds; reason duration_limit retained |
| Delivery never resumes | Ended with delivery_timeout after the 20-second grace; playable prefix retained and explicitly warned, not called normal EOF |
| Actual source EOF | stream_ended, no delivery gap invented |
| Real recording Stop handler with deliberately slow thumbnail work | Acknowledged in 0.000884 seconds while finalization continued; persisted quality read back correctly |
| 1920×1080 copied-video Stop during a pause | Acknowledged in 0.000523 seconds; saved file remained 1080p and passed strict full video decode |

All seven saved candidate files passed strict FFmpeg video decoding. Recovery was idempotent and preserved the saved bytes/catalog row. The existing recording integration suite also passed: API registration/shutdown, settings bounds/persistence, repeated Start and stale Stop, safety cutoff, audio/video, local-only triggers/deletion, watched-state preservation, natural EOF, archive importer/missing-row recovery, invalid recording exclusion and the forced thumbnail/reconciliation race. These used only synthetic catalogs and copied-derived fixtures.

Twelve focused tests pass for cancellation, exact byte order through recovery, bounded starvation and diagnostics, blocked-recorder cancellation, correct backpressure attribution, local-only input validation, timestamp-gap reporting and honest duration-shortfall reporting. Additional copied API checks pass for historical unknown quality, missing clip404, metadata path409, and fixture restoration.

The actual candidate Windows WPF components passed unshown integration checks: active stall text/Stop availability, finalizing controls, saved warning display, Playback navigation/no-selection/Close fences and no warning request for Cloud clips. Destination guards/private settings prevent live destinations. No desktop automation or user-window manipulation was used. Windows Release build passed with zero warnings/errors using existing local dependencies. The initial restore attempted unavailable NuGet audit metadata; the final restore/build used the local package cache with auditing disabled, with no new dependency installed.

Final edits after the full six-case native run were warning grammar and moving read-only quality lookup to a worker thread. All 12 focused tests and the native API guards were rerun against those final edits. No recording input/lifecycle behavior changed after the native/HD passes. The frozen source manifest and build hash identify the exact final candidate.

## Limits and next gate

This fixes local stall/cancellation/reporting behavior. It cannot reconstruct video the camera never delivered, identify the upstream camera/Wi-Fi/Blink cause, or guarantee that a constant-frame-rate source has not already repeated images. Delivery gaps and saved-media timestamp gaps are reported separately. The older263230101 boundary shortfall is not retrospectively repaired, and no historical original was altered.

Live mode has not been tested, and a fresh packaged Windows/controller check under ordinary recording/review load remains before deployment. Tests use a low-priority private Pi scope limited to 75% of one CPU core, not a throughput benchmark or a production resource guarantee. No physical camera restart/reconnect, fresh capture or full-resolution multi-camera endurance claim is made. Preserve the 150-second production safety setting and three excluded features when later packaging. Reconcile source pins/helper release metadata for a future complete bundle; this folder is not an installer.

An initial one-second drain guard was too strict with three simultaneous FFmpeg probe starts in the private CPU-limited test. It was replaced by a bounded, cancellable recorder-drain budget and separate backpressure telemetry. The failed test's own scope was verified and stopped; no live service/helper was stopped. Corrected cases pass. The test harness producer cleanup was also corrected to drain/reap its own pipe processes. An initial C# host build needed System.Windows.Application qualified; corrected host passes. Frozen artifacts retain the first candidate separately.

## Preservation and resume

Postflight verifies all 169 installed source hashes, helper/policy hashes, DVR/identity/standby PIDs/restart counts and21 exported original-file hashes unchanged. The same PC supervisor 7404 and slots 5604/7336/4000 remain alive. Pi standby is idle with no model process. No private recorder/FFmpeg/test process remains. Test files stay outside Recorded Clips and production queues.

Workspace: C:/Users/DanSu/Documents/Codex/2026-11-03/good-morning-sage-can-x20/work/recording-stalls-20261130.
Pi private area: /home/dan/BlinkDVR/.deployment-checks/recording-stalls-20261130.
Key evidence: evidence/{scope-proof,unit-tests,pi-integration,pi-hd-check,pi-postflight,pc-postflight}.json; source-manifest.json; windows-source-manifest.json; private Pi evidence/api-guards.json. Source candidates are under source/ and windows/. Native test drivers are integration.py, hd-check.py and source/tests/test_live_recording.py.

Resume with a separately scoped packaged check of this recording-only candidate. Leave the deployed system unchanged until that gate passes and deployment is explicitly authorized. Do not package the unrelated unfinished identification working tree.
