# Broader offline performance-candidate check — November 29, 2026

COMPLETE: broad recovery gate FAILS. C1.2.131 / H1.0.59, 171 verified runtime pins. All ten fresh candidate inferences and native source transfers complete, but three known animal scenes still have zero animal cards. Six animal controls pass; the empty control passes. No deployment or live requeue. Three live PC slots and Pi standby remain unchanged; automatic zoom, shadow adjustment, and the presence-only recovery fallback remain off. Private distant detector search was enabled for the copied tests only.

## Completed fresh controls

| Clip | Physically checked animals | Animal crops | Native confirmations |
|---|---|---:|---:|
| 263120406 | Two separate Cats | 3 | 2 |
| 263120407 | Two Cats and one Dog | 5 | 3 |
| 263140319 | Light Dog and black Dog | 8 | 2 |
| 263300005 | Bella, one Cat | 3 | 1 |
| 263300050 | Jiminy, Kushka, Lola on rack: three Cats | 6 | 3 |
| 263320242 | Three Dogs and three Cats, including Lola | 24 | 6 |

49 animal crops require 17 confirmations, saving 32 compared with confirming every crop. These are actual fresh helper analyses, accepted by the isolated native Coordinator, then tested with one named-identity action per path and separately with one reviewed-Unknown action per path. Alternative confirmation tests are not double-counted in savings. Other animals' records and original JPEG bytes remained unchanged; accepted paths were not rescored. Review pending cleared after all subjects were confirmed. 263320242 also has one Person card confirmed separately. 263120406 has four real Person observations; this test does not claim one confirmation per person there.

The helper's intermediate Unknown Dog in 263120407 becomes Dog during native controller scoring. Do not mistake that intermediate abstention for the final card. All final animal Types in the six controls are correct.

263320242 retains exactly all 25 original source crops (24 animal and one Person), original JPEG hashes, source keys, Types, geometry, and path memberships from the previously physically checked full2 result. No clearer photo was removed to obtain fewer cards.

## New coverage gap

263320238 (Pergola) still returns zero animal crops, including after native acceptance. A light animal is visibly moving by the chairs. Its precise Cat subtype was provisionally inferred during screening; the zero-animal miss is a failure regardless of subtype. The search made 525 calls with 23 exact-cache hits. Its only three refined proposals were weak Dog hints (confidence0.10–0.12), insufficient for admission; it did not invent a confident Dog label from them. No manual location or label was fed into inference.

This is a recovery-coverage failure, not an analysis exception or failed submission. An empty result is technically accepted but does not meet the physical animal-count goal. The conditional packaged Windows/Pi three-isolated-slot gate is ON HOLD, not passed.

## Additional controls and original-search comparison

- 263330255: Dan confirmed a Cat under the Pergola table. Fresh inference and actual native acceptance both finish with zero animal cards. This fails Cat presence/recovery. The original corrupt final frame is retained and the verified prefix is used under the existing decoder policy; the Cat is present throughout that usable prefix.97 search calls yield no body proposal. A model-free replay of the actual 18 source-frame guide dates shows the under-table region receives a guide early; guides then disappear as the scene stays still. It is not correct to claim the Cat was never looked at. Diagnostic output: 40398-guide-coverage.jpg and40398-guides.json. No manually supplied Cat box entered the detector or scoring.
- 263330207: Dan confirmed a Cat inside the Catio cage. Fresh inference and native acceptance both return zero crops after 569 search calls and no body proposal. This is another missed-animal control. Initial visual screening incorrectly considered the scene empty; corrected positive-control metadata is saved. The Cat is visible behind the middle cage mesh in the closer diagnostic view. Reconstructed motion guides do approach the cage at some dates; there is still no NN body proposal. No empty-scene success is claimed for it.
- 263320194: completed-human-identity-review Water Bowl recording with zero retained detections; full-scene and native-rack screening show no visible animal. Fresh inference and actual native acceptance produce zero stored subject cards. PASS for this one real empty-scene control (about 4.4 seconds), not a synthetic recording. A single corrupt trailing frame is excluded under existing decoder policy; the original is retained. Virtual Unknown Motion is not a stored animal crop or a false subject card.
- Matched-input original C130/H58 nine-view search on 263320238 also finishes with zero crops. It uses identical video bytes, reference bytes, and motion zones on a separate copy. Original search: 768 calls; optimized: 525. The miss is present in both versions, so this control demonstrates no pruning-caused recovery regression. It remains a real discovery failure. Whole-run elapsed/CPU timings are retained, but model/cache order differs, so no paired whole-clip speed/CPU claim is made from this comparison.

## Timing limits and package status

These broad runs are fresh correctness controls under ongoing normal work, not paired per-clip speed benchmarks. The previously paired 263320241 result remains 837.937→659.610 seconds and 1589.578→1225.672 worker CPU-seconds; do not extrapolate that 21.3% elapsed /22.9% CPU saving to this entire set or to three concurrent slots. The packaged three-slot sustained/load check has not run in this turn.

Local packaged-prep verifies 171 source files and 18 unchanged Windows package files, with a disabled private three-slot configuration. Preparation is not execution, a gate pass, or deployment. No product source was changed during this broad-check turn.

Zero-card native reports have no confirmation action to test. An initial generic success flag for review-pending clearing was corrected to null/not applicable in those reports; accepted packets and catalogs were unchanged. See zero-card-harness-correction.json. A technically accepted empty result is never counted as a one-confirmation-per-animal success when a real animal is known to be present.

## Cleanup and next point

All owned private Python and FFmpeg processes exited normally; no process kills were needed. All three private configurations remain disabled, no copied Windows app was launched, and no private Pi API service was started. The final live checks retain the same supervisor/three worker PIDs and all 170 installed PC source pins. Pi DVR, identity service, and standby PIDs/configuration/policy remain unchanged with zero restarts; standby has no model process. All three excluded features remain off. Original live analysis/reviews were not requeued or changed.

Next work is actual animal-body recovery in the three missed scenes, using bounded original-pixel detector searches and independent Type evidence while retaining false-background rejection, path separation, and tamper checks. Repeat broad recovery before the conditional packaged Windows/Pi and three-isolated-slot load gate. No commit or deployment was performed.
