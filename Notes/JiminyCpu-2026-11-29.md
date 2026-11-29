# Offline Jiminy typing and CPU work — November 29, 2026

Status: source C1.2.127 / helper H1.0.55 dated Nov29; NOT DEPLOYED. Windows remains W1.1.77; live controller C1.2.125 and helpers H1.0.53 unchanged.

## Jiminy correction

263300050 previously discarded Jiminy’s clear, small Cat endpoint while retaining a weaker Dog label. The route size denominator also included padded context views. A motion-established path can now use a clear original detector endpoint with an independent, useful original detector view as support. Original frame-prefixed Cat/Dog proposals only; no recovered guesses voting for themselves. Duplicate images, inadequate confidence/detail, insufficient time separation, and strong opposing reference evidence cannot authorize the correction. No identity-name vote or path membership relaxation.

Fresh inference on the final guarded source matches the initial candidate packet exactly after removing only lease token/manifest SHA. All six crops are Cat: Jiminy 3, Kushka 2, Lola 1. Three separate confirmations complete the three cats; a second copied-catalog test assigns their real names with one action each. Other rows/JPEGs stay unchanged; accepted paths invoke no rescoring.

## Path checks

Three fresh private PC jobs ran simultaneously with Torch2/CV3/ORT3 and unchanged 8 MiB feature cache, independently of live jobs. A final Jiminy-only fresh rerun checks the guarded source with the rejected frame cache removed. Native Pi Coordinator export/commit checks ran on copied catalogs with original video/gallery hashes, source-pixel checks, membership reproduction, and duplicate-commit idempotency. Older crossings reused recorded detector evidence and their prior exported galleries, then replayed association/publication on final native Pi source; these are not fresh neural detections. No new WPF UI test was performed this turn.

| Clip | Animal crops | Confirmations |
|---|---:|---:|
| 263120406 | 3 | 2 |
| 263120407 | 5 | 3 |
| 263140319 | 8 | 2 |
| 263300005 | 3 | 1 |
| 263300050 | 6 | 3 |
| 263320183 | 15 | 3 |

Total 40 animal crops, 14 confirmations: 26 fewer than crop-by-crop review. All animals remain separate; correct Cat/Dog typing, no backgrounds, one action per animal. Person crops remain pending separately. Lola’s valid singleton card does not require a multi-member path_key.

## CPU work and limits

Replay-local SHA256-keyed presence-rank memoization reuses only comparisons against the same frozen gallery and source feature. It does not cache source pixels, membership authorization, publication fences or training state. It resets for every replay; maximum 256 source-bound features. PC route presence already had this reuse, so this optimization primarily targets Pi validation.

Paired native replay uses the same typing-fixed source with memoization removed for baseline, then candidate/candidate/baseline, with original decode/source/membership/detail checks and the same Nice19/150% quota. Parent and renderer child CPU are both counted; all four encoded outputs are byte-identical. The first baseline includes cold ranking initialization; inspect the reversed warm baseline too. This is a subsystem benchmark, not a sustained PC throughput claim.

Baseline mean total CPU 147.44s; candidate 144.75s (-1.82%). Mean elapsed 122.20s → 119.88s (-1.89%). Type comparisons 99 → 53.

The reversed warm baseline used 144.86s CPU versus candidate mean 144.75s. The small aggregate difference is not a dependable total-CPU gain; the clear result is 46 fewer type comparisons with identical outputs.

Rejected wider exact-frame LRU: all 621 requested frame hashes matched, but both versions read 15,912,806,400 pixel bytes with 6 renderer starts. Baseline 64.35s/210.80 combined parent+pixel-renderer CPU; prototype 64.65s/210.50. Cache footprint increased 12.44→62.21 MB without useful savings, so portable_video.py was restored. Do not attribute the single-cat vs three-process timing difference to optimization. Prior profiling still places most whole-clip cost in YOLO/SSD/detail inference. No broad neural sampling reduction or new dependable full-clip throughput gain is established here.

## Additional scheduled-frame prototype

A separate renderer experiment supplies each pass’s complete frame schedule before decoding. H.264 integrity still scans the full recording; only transfer/color conversion of unrequested frames is avoided. This is NOT in C1.2.127/H1.0.55 and is NOT an enabled application feature. It changes neither crop selection nor resolution. Every requested frame’s full pixel SHA matches the current renderer, including edge crops and shadows.

Two repeats of the 263320183 access trace each verify all 621 frames. Mean parent+pixel-renderer CPU 207.17s → 76.46s (63.09% less); BGR pipe bytes 15,912,806,400 →3,888,000,000 (75.57% less), still 6 starts and 12.44MB endpoint cache. Bella 263300005 (341 reads) and three-cat 263300050 (601 reads) also pass exact pixel parity. This is a fixed-schedule decoder-stage result, not measured end-to-end analysis throughput. First flat 452-term filter expression failed to initialize; compressed consecutive ranges fixed the prototype. Production integration still needs a bounded schedule API, error/cleanup tests and fresh full-model/package checks before claiming an application gain.

## Verification, isolation and limitations

151 targeted/full regressions pass, including endpoint correction and opposite-species symmetry, weak/duplicate/tiny/recovered/contrary-context rejection, source/tamper/ownership guards, exact preprocessing, cache scope and missing-feature rejection. Source 162pins match the repository. Models, crop geometry, configured caches and live helper concurrency unchanged.

Initial private setup attempts retained: missing run-temp directory, older file-symlink archive root rejected by path-escape guard, CPU test missing its required identity_db, and an older truth key containing Dog while the same source frame/box retained a Cat detector claim. The last harness now matches identical frame/box coordinates independently of that broad detector label. Harnesses were corrected; no production safeguards were weakened. Historical fixture-bound portable tests unavailable in this workspace were not represented as passing; current exact real-frame oracle and shared source checks cover this change.

No deployment, live requeue, service restart or commit. Three live PC slots unchanged. Automatic zoom, shadow adjustment and recovery fallback OFF. Final health/config/source-pin and private-process cleanup evidence retained. Next gate before any deployment: packaged app/controller verification of this final source, then a matched sustained three-slot test if claiming overall speed improvement.
