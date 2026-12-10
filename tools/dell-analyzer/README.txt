BlinkDRS Dell monitor1.1.3 / analyzer wrapper1.1.8 - December10,2026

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
Three workers; Torch/OpenCV/proposal1/1/2. Pi heavy commits remain serialized,
CPUQuota100%, MemoryMax1536M, swap0. Wrapper1.1.7 permits one bounded claim
preparation alongside a commit (CPU50%, MemoryMax512M, swap0). Models, frames, thresholds,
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
serialized. Monitor remained1.1.1, pinned inference/runtime remains1.0.63.

Transport 1.1.3, December 7, 2026: fresh queued-claim tickets take priority
between serialized Pi validations; stale tickets expire. Pi scoring fence
1.2.136 revalidates actual pinned inputs and scoring-gallery eligibility
instead of rescoring for unrelated new recordings. Recognition unchanged.

Monitor1.1.2 / transport1.1.6, December8,2026: transient helper-status
sharing violations report stale telemetry and retry without tearing down healthy
workers. Real child exits and configuration/resource safety checks remain active.
Commit replay uses a bounded512MiB exact motion-frame bank with lazy spill;
ordinary frames remain64MiB. Matching retains its180second allowance. Exact
review-picture source loading has a separate cumulative120second allowance;
cancellation remains active during reads, and the existing900second Pi commit
RPC limit remains. Total validation wall time can therefore be longer than the
old association wall limit. No source/recognition check, pixel, model, threshold,
route operation/order or publication fence is removed. Pi remains one thread.
These flags apply only to Dell commit replay; Dell inference and Pi fallback
retain their prior budgets and thread/recognition settings.

Transport1.1.6 also centralizes version/date metadata so wrapper status, RPC
events and wait records report the installed component consistently. This
logging-only correction follows a safe drain; analysis behavior is unchanged.

December10 qualified proposal budget: Dell uses two ORT proposal threads per
worker, with Torch/OpenCV1. Every Pi RPC retains Torch/OpenCV/proposal1/1/1.
The8MiB feature cache, graphs, frames, thresholds and native input/review guards
remain unchanged. Three full private clip packets matched exactly; compute
time improved12.9%in the paired test. Live turnaround includes Pi validation.
Monitor1.1.3 validates the local budget at boot. Installation metadata version
1.1.2 identifies the existing installed task, not the active monitor version.
