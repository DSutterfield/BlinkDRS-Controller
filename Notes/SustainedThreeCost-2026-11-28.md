# Sustained three-slot offline check — November 28, 2026

The candidate used 2.28% less helper CPU in this run. A dependable throughput gain was not established: combined throughput rose only1.28%, with opposite results in the two matched comparisons. Physical path completion passed; automatic typing failed on the same existing Jiminy case in both versions. Keep the candidate offline while the fresh typing failure is addressed. No deployment or commit.

## Comparison

24 complete fresh analyses across3 fixed copied controls,6 jobs per round,3 persistent private model processes,2 jobs per model. Order baseline/candidate/candidate/baseline; the final pair reverses each slot's clip order. Baseline is deployed C1.2.125/H1.0.53 source; candidate is the unchanged packaged C1.2.126/H1.0.54.162 source pins verified. Only two functional changes: exact memoized seed-distance selection and exact owned-buffer scalar SSD normalization; two release stamps also differ. Source unchanged during this task.

Three analyses overlapped for53.31 minutes, peak3. All7376 SSD preprocessing inputs per six-job round were preserved; candidate scalar path active in every slot. Same recorded zones, immutable video/gallery inputs, identical seeded per-slot variant caches, weights, Torch2/OpenCV3/ORT3 threads,8MiB feature cache. No profiling overhead. Actual production run_one/analyze and model code; local-only test transport cannot claim production work. Timers include local staging, full inference, encoding and local acceptance. Model startup/compilation (~14.5–15.5seconds per round), network and Pi source validation are excluded. This is a controlled inference backlog comparison, not an end-to-end production SLA.

| Round | Six-job minutes | Total helper CPU seconds |
|---|---:|---:|
| 0-baseline | 17.01 | 3467.8 |
| 1-candidate | 16.37 | 3376.4 |
| 2-candidate | 14.94 | 3088.3 |
| 3-baseline | 14.70 | 3147.6 |

Combined baseline22.71clips/hour versus candidate23.00. First pair: candidate3.72% shorter elapsed and2.63% lessCPU. Reversed pair: candidate1.58% longer elapsed and1.88% lessCPU. Combined CPU6615.41→6464.75seconds; elapsed1902.63→1878.60seconds for12jobs/version. Workload variation exceeds the aggregate speed gain; do not carry forward the earlier single-slot7–21% speed observation as sustained three-slot improvement. Both matched CPU comparisons improved modestly. No extra threads, cache memory, omitted work or inference precision change.

## Fresh paths and confirmations

Every clip's eight fresh results, across both versions and cold/warm order, are identical after removing only the private lease token and manifest digest. This includes every observation, feature, proposal and JPEG. Private C126 Pi Coordinator accepted all24 using native source pixel, geometry, reference, membership, revision and publication checks; each has one accepted lease and idempotent replay. Validation ran at150%CPU/Nice19/3GiB. No native validation limit or tamper guard was relaxed.

263320183:15animalcrops across lightDog5/darkDog6/Cat4; all16 original native crops/JPEGs retained, including3Person crops. Three confirmations completed the animals while Person rows remained pending and unchanged.263300005: Bella,3Catcrops,1confirmation.263300050: Kushka2/Jiminy3/Lola1, three separate physical animals. All8fresh analyses of263300050 fail automatic typing: Jiminy isDog, already in the PC packet before Pi transfer/review. This occurs in4baseline and4candidate runs; it is one recurring issue, not eight independent regressions. Its cause needs investigation; output parity shows the speed patch preserves it.

Strict automatic-typing failures remain recorded. A separate confirmation diagnostic verifies that one Cat confirmation corrects Jiminy's entire path and that Kushka and Lola each finish with one confirmation; Lola's single crop correctly has no multi-member path key. Every confirmation preserves other animals/Person rows and all JPEGs, with prepare_detections/rescoring calls0. Across repeated runs:56 confirmations finish192animalcrops,136 fewer than per-crop review. Across the three unique controls:7 confirmations for24animalcrops,17 saved. These are physical membership/type-completion checks using deliberate Unknown Dog/Cat choices, not a named-recognition accuracy claim.

## Responsiveness and normal operation

Two actual copied W1.1.77 Windows playbacks reached Finished at15seconds during baseline and candidate load; labels stable. The user's live window was left open. Separate full-gallery copies passed7native confirmation-response calls,0.46–2.84seconds, including Jiminy's Cat correction. These seven extra diagnostic calls are separate from the56 above.

763 private health+sync samples, maximum0.560seconds; live Recorded Clips probes maximum0.839seconds. No measured health/list errors. Live health median0.0058seconds, p950.023, maximum3.810. One3.81-second sample came from a CPU-capped, heavily throttled monitor; uncapped rechecks were0.010–0.071seconds. The monitor's database bookkeeping was reduced to once/minute, retaining five-second health probes and the original outlier. Do not infer a sustained server stall or erase the sample. Private API dashboard settings/camera-thumbnail404s are expected omissions in the isolated fixture; review/sync/identity behavior passed. Minimum PC free memory17.31GiB; minimum sampled Pi available5.67GiB. Raw PID polling includes a reused/stale process ID; the verified3-slot maximum uses actual analysis start/end intervals and the owned process records.

Live production helpers were mostly idle during the timed rounds. A natural recording263320306 arrived during the Pi validation tail, after timed PC inference ended; it downloaded and completed normal live analysis.263320307 also downloaded and was running at the final read. Cloud polls continued, recorder/archive/catalog healthy. This verifies observed normal intake, not recording-loss rate or six simultaneously busy model processes. Review/job counts fell slightly with ordinary catalog retention; original confirmed-crop count stayed8456. No scripted production identity edit, requeue, config change, restart or deployment.

## Cleanup and next work

LiveC125/H53/W77 retained. PCsupervisor12480/workers12648,11468,1204 alive; configuration byte hash and162installed source pins unchanged. PiDVR821596/identity821631/standby821867 active with unchangedPIDs/NRestarts0. Automatic zoom, shadow adjustment and35931recovery fallback remainOFF. All private model, runner, publisher, monitor, tunnel, app and Pi test units stopped; private helper config disabled. Source, footage and catalogs retained privately for reproduction. All later human reviews remain authoritative; never restore a test catalog over production.

140 regressions passed against this exact candidate in the preceding packaged check; no product edit since. Setup-only corrections are retained separately: missing copied vendor folder, validation-script syntax, deriving catalog IDs from job names because the wire omits them, matching the Windows Transport route environment, and waiting for asynchronous API readiness. None affected valid timed inference rounds or weakened a runtime check.

Recommendation: retain the small exact CPU optimizations offline. Fix fresh PC typing of Jiminy in263300050 and seek a larger whole-clip improvement before calling these a clean deployment gain. A future release still needs its final bundle/rollback backup verified before controlled deployment, if authorized.
