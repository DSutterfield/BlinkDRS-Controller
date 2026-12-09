Private Water Bowl profiling experiment, 2026-12-09

RESULTS.txt and results.json contain the audited findings. No production
component was deployed or modified. The source-frame cache is a private
prototype, not an installable production update.

case.py profiles native route replay, detail validation and read-only scoring.
guard-1.0.0.py records the initial observer; guard.py is observer1.0.1,
which adds direct cgroup peak/limit reads and baseline-quality checks.
candidate.py installs the bounded exact-pixel suffix cache inside a private
case process only. test_candidate.py covers its bounds and source binding.
The two plan JSON files record the seven serialized case runs and control.

Private inputs are deliberately excluded: original videos, retained Dell
packets/manifests, the frozen reference DB, model assets and per-machine policy.
They remain in the authorized Pi archive:
 /home/dan/BlinkDVR/.deployment-checks/water-profile-20261209
The scripts use that fixed archive and the pinned deployed1.2.137 runtime.
They also use the earlier same-day private Dell route-policy snapshot.
Do not run against another catalog/reference set or overwrite prior run IDs.
Do not import the prototype into a production worker.

Original fixture equivalence checks require every reference guard row/policy,
full reference context, clip context, source SHA and native evidence checks.
Only private in-memory manifest reference-file binding may differ after that
proof. No live snapshot or publication fence is relaxed.

Tests were run on the configured Pi with its existing AI venv:
 PYTHONPATH=/home/dan/BlinkDRS-Controller OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
 /home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B test_candidate.py
Six tests passed. All three prototypes matched both canonical recovered rows
and prepared scoring results byte-for-byte, with identical frame request order.

Raw observer/API/journal files and per-run observations/prepared data remain
private. The JSON report contains result/evidence digests and sanitized health
metadata. analyze.py and write_report.py reconstruct the report from the saved
local work/water-profile-20261209 evidence, from the original Codex workspace.
The archived text source has normalized final newlines; executed originals are
retained in the private work/SSH archive.

A production implementation still needs an explicit attempt-scoped cache API,
cleanup at validation completion and source-mutation/cancellation/resource
regressions, followed by a controlled live pilot. This experiment does not
establish a sustained accepted-clips/hour improvement.
