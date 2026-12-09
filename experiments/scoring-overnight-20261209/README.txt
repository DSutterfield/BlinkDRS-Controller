BlinkDRS overnight scoring observation - December 9 to 10, 2026

Matched windows (America/Chicago):
Baseline: December8 20:00 through December9 07:00, exactly11hours.
New fix: December9 20:00 through December10 07:00, exactly11hours.
The prior morning report extended to07:16:48; its169clips/14.98perhour are
not the matched baseline. The frozen matched baseline is168clips/15.27perhour.

The Pi observer is independent of the laptop and enabled across a Pi reboot.
Unit blink-scoring-overnight-20261209.service records from setup through07:05;
only samples inside20:00-07:00 count in the overnight comparison. It uses10%
CPU quota,128MiB RAM, no swap, low IO priority and60-second sampling. It reads
the live catalog through read-only SQLite. No analysis service was restarted.
Pi remains one thread, validation CPU one core/MemoryMax1536MiB/swap0; Dell
remains three workers, each Torch/OpenCV/proposal1/1/1. Controller1.2.139 and
the128MiB frame cache remain enabled. Machine source pins are unchanged.

Only temporary operator audit-directory logging was enabled, after a private
600-mode config backup. Replay audits contain times/cache metrics/cgroup limits,
not embeddings. They allow joining replay finish to authoritative acceptance.
At07:05 the observer clears only its own exact audit-directory setting. It does
not change cache/scoring flags or cancel current work. The morning collector
recovers that same owned cleanup if necessary. Keep the private backup private.

One-time current-chat follow-up is ACTIVE at07:15AM December10:
automation f48c61ca-3b4d-4d19-aa24-d48b74de1dd4.
It must pause after reporting, without archiving this chat. Scheduled execution
uses the Codex app on this device; Pi measurements do not depend on its being on.

MORNING COLLECTION
1. Run run-collect.sh with the existing fingerprint-verified Remote.dll helper.
   collect.py is already staged on Pi and asserts a complete cutoff. Do not run
   it early or pretend a partial night is complete. Download overnight-evidence.zip
   from /home/dan/BlinkDVR/.deployment-checks/scoring-overnight-20261209.
2. Safely extract only contained relative paths into a NEW morning folder and
   verify every evidence-manifest SHA256 before deriving results. Preserve raw
   packets, source media and completed receipts; never requeue or reset jobs.
3. Read/copy DellAnalyzer/data/rpc-events.jsonl and data/logs/slot-*.log* over the
   existing share. Freeze bounded raw evidence privately. Verify fresh Dell
   data/status.json, all3slots alive, config max_slots3/threadsettings1 and package
   hashes. Do not copy models, credentials, entire slot directories or catalogs.
4. Compare the exact window with baseline-matched.json and original raw evidence
   in work/index-morning-20261209. Use authoritative unique accepted catalog IDs;
   show receipt count separately if duplicates. Distinguish failures at cutoff,
   returned attempts, transport/conflict errors and scoring retries. Count busy
   warnings in journals, RPC and slot logs, with source coverage. Successful
   bridge stderr is not retained by transport. Compare sampled memory/cgroup
   peaks/OOM, host reserve and matched loopback endpoints; do not substitute LAN
   response samples or parent lifetime peaks for per-job validation memory.
5. Diagnose every accepted client elapsed>=600seconds; job_details in
   analyze-baseline.py shows the exact joins. Client elapsed begins after claim
   returns and includes transfers/inference/upload/gate/Pi validation. A receipt
   time minus claim-response time is a proxy if client logs are absent. Report
   missing coverage; pre-commit time is not pure inference or CPU time. Join each
   replay audit by token, then redact tokens and audit filenames from Git output.
   Also examine returned and unfinished attempts >=600seconds: match cutoff active
   owner/catalog IDs to Dell claim/heartbeat tokens and distinguish carry-in work
   from clips claimed during the window. Do not discard slow unfinished clips.
6. Account for camera mix, activity/idle samples, arrivals and cloud disruptions.
   Last night includes a cloud/DNS interruption; today's frame-cache and scoring
   updates both differ from that baseline. Do not claim a paired causal speedup
   from overnight accepted/hour. The retained-clip same-input test is separate.
7. Verify health/About1.2.139, exact172source pins, Pi threads1 and Dell3workers.
   Verify audit-cleanup.json or recover only the exact owned directory. Once
   complete, disable/remove only this observer's hash-verified systemd unit;
   preserve its recordings/evidence, and leave all production services running.
8. Save a full report under outputs; sanitize evidence (no lease tokens, vectors,
   credentials/media/catalogs), document/commit/push as authorized, report in this
   chat and pause the one-time automation. Make no tuning changes during the test.

Initial long-clip investigation and baseline were completed before the window.
See setup-report.txt, baseline-matched.json and long-clip-investigation.json.
These fixed-date scripts are archived observation tools, not a generic installer.
