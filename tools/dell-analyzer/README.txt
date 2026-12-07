BlinkDRS permanent Dell analyzer 1.1.1 - December 6, 2026

Run ONLY on Dell DRS01_SVR, in DanSu's normal Windows account.
Open SharedFiles > Dell-Analyzer-Service and double-click Install-Dell-Analyzer.cmd.
Approve the Windows administrator prompt. No Microsoft password is saved by this installer.
Allow up to 12 minutes for the three model checks. Tell Sage the final message.
The laptop keeps analyzing during installation. Dell starts with analysis DISABLED.

What is installed
An always-running task named BlinkDRS Dell Analyzer, under LOCAL SERVICE,
with an at-startup trigger and automatic restart on failure. No interactive
sign-in or Remote Desktop session is required. Actual noninteractive model,
thread, and fingerprint-pinned Pi connection checks must pass before handover.
Three workers; Torch/OpenCV/proposal 1/1/1. Pi claim/commit remains serialized,
CPUQuota100%, MemoryMax1536M, swap disabled; models, frames, thresholds,
recognition environment, source and revision/publication checks are preserved.
Private test optimizations and Dell Torch2 are NOT enabled.

Installation uses AppData/Local/BlinkDRS/DellAnalyzer. The existing verified
runtime remains in AppData/Local/BlinkDRS/DellBenchmark/runtime. Keep that
runtime folder: the permanent analyzer depends on it. Models and original
recordings are not moved. No controller source or catalog is replaced.
LOCAL SERVICE gets read/execute access to that runtime and modify access to
its own analyzer folder. The prior runtime root ACL is saved in this package.
The existing Dell SSH identity is copied locally into the new protected key
folder. No private key or Windows password is sent to the laptop or chat.

After qualification
Sage verifies startup after a Dell reboot, then pauses new claims, drains
the laptop, stops laptop helpers, starts the three Dell models and verifies
their readiness before releasing the pause. Pi stays the controller/archive
server and its existing one-thread fallback is retained. File shares remain.

Status and recovery
server-status.json: permanent supervisor and current worker status.
startup-check.json: account/session/thread/model/connection qualification.
config.json: enabled=false means no new analyzer work; routine disable must
follow a safe lease drain. safety-stop.json requires review of low resources.
Do not restart the old pilot or run laptop helpers during Dell handover.
Sage retains laptop configuration and a safe rollback route.

References
https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtaskprincipal
https://github.com/PowerShell/Win32-OpenSSH/wiki/Security-protection-of-various-files-in-win32-openssh


Transport component1.1.2, updated2026-12-07: completed packets retain their
lease and exact bytes while Live View blocks Pi acceptance. Heartbeats continue;
source/review/expiry fences remain. Fresh scoring retries count actual Pi RPC
time toward the existing30minute work budget rather than idle gate/view waits.
A bounded2second claim handoff follows acceptance; heavy Pi actions remain
serialized. Monitor remains1.1.1, pinned inference/runtime remains1.0.63.

Transport 1.1.3, December 7, 2026: fresh queued-claim tickets take priority
between serialized Pi validations; stale tickets expire. Pi scoring fence
1.2.136 revalidates actual pinned inputs and scoring-gallery eligibility
instead of rescoring for unrelated new recordings. Recognition unchanged.
