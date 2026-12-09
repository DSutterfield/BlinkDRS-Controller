BlinkDRS Catio post-replay investigation, December 9, 2026

Current audited results: RESULTS.txt and results.json.
Controller 1.2.139; Pi one thread; Dell three workers, each Torch/OpenCV/proposal
one thread. The existing 128 MiB frame cache remains enabled. New trusted Pi
prepared_identity_scoring=True enables exact gallery preparation per attempt.

Problem: original Catio 42669 spent 231.72 seconds between frame replay and
acceptance. Full-gallery reproduction locates the cost in repeated scoring
preparation, rather than final publication. Complete same-input observations,
prepared recognition/review output and rolled-back publication semantics agree
across baseline and both optimized trials. See RESULTS.txt for timings, live
observations, bounds and the six unchanged broader regression failures.

Authoritative deployed sources are the five normal repository modules, not a
patch applied by these experiment scripts. Qualified SHA256s are recorded in
candidate-hashes.json. Deployment inventories and export_pinned_runtime.py
reproduce the complete runtime at deployed-pi-1.2.139-20261209. Historical baseline
bytes remain reproducible at deployed-pi-1.2.138-20261209 and commit f034a014.

These are archived experiment/orchestration scripts with fixed private paths,
specific input IDs, run-directory guards and one-shot deployment assumptions.
They are NOT a general installer or safe-to-rerun production workflow.
build-candidate.py requires the original 1.2.138 baseline plus the embedded
scoring-internals.py template; it cannot patch an already updated 1.2.139 tree.
case.py/baseline runs also require restored baseline runtime modules. Running a
baseline-labelled case against today's source would not reproduce the baseline.

Private fixtures stay outside Git: retained Dell packet/manifest/receipt, source
clip, full catalog/reference snapshots, gallery vectors and raw scoring output.
The private archive is under BlinkDVR/.deployment-checks/catio-post-replay-20261209
on Pi and work/catio-post-replay-20261209 in the local workspace. Evidence ZIP
entries have a SHA256 manifest; validate it before interpreting derived results.
Published results omit lease tokens and private audit filenames.

Private cases recreate native route replay certificates, preserve input/reference
and publication fences, use a read-only scoring connection, and roll back private
publication. No production recognition threshold, crop, reference, source or
publication guard was relaxed. All source media and completed work are retained.

The 30-minute live check begins after a safe drain/fresh model startup. Its clips
and camera mix differ from the original Catio. Accepted/hour is descriptive,
not a paired throughput improvement claim. Per-job memory peaks are sampled
validation cgroups, not whole-host overnight peaks. Successful RPC stderr is not
retained by transport, so warning counts cannot establish absence of unrecorded
nonfatal bridge stderr messages. No camera Live View was started just for testing.

Maintenance: Pi helper config prepared_identity_scoring=False atomically disables
reuse on subsequent RPCs without cancelling completed/in-flight work. Do not
change Pi thread limits, Dell slots, validation_frame_cache_mb or source pins for
this rollback. Audit-directory logging is temporary and cleared after the live
check. A full source rollback requires paired source/config/policy pins and an
idle drain; use backups, never reset queues or discard pending completed packets.
