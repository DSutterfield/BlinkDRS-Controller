# Offline failure repair â€” November 28, 2026

Both copied failure cases now complete. Nothing deployed, restarted or requeued live. Three live PC slots remain unchanged; automatic zoom, shadow adjustment and the recovery fallback remain off. Source and settings checks are in repair-postflight.json.

## Results

| Clip | Final fresh analysis | Review result |
|---|---:|---|
| 263320020 | 214.0 seconds | One crop / one card / one confirmation. Type remains Unknown; no Cat/Dog guess invented. |
| 263310261 | 371.8 seconds | Two Cat paths; 23 crops (19 native plus four additional real views), two confirmations. |

263310261 retains all 19 native crops: ten belong to the light cat and nine to the dark cat. Four additional original-frame crops belong to the dark cat, giving final groups of ten and thirteen. Dan confirmed the light animal is a Cat. Source keys were annotated from video/crop inspection, without using predicted names. Confirming either path finishes all its members, preserves the other animal and every JPEG, and does not call scoring. Review stays pending after the first cat and completes after the second. Versus reviewing the original 19 crops, this saves 17 confirmations. Individual-name accuracy was not established; copied confirmations use Unknown Cat rather than inventing names.

The uncertain animal in 263320020 can be confirmed once as Unknown Type. This fixes the failed job, not the underlying lack of useful image detail. That limitation remains visible.

## Changes

- subject_type_learning.py: defer only SQLite BUSY/LOCKED errors, including extended codes, in pending-sample reads and reference saving. Existing five-second connection wait stays bounded; stop the batch after one busy save and retry on a later worker pass. Obtain the writer before rechecking current human edits, crop bytes, exclusions and holdouts. Other database errors still surface. A full production-connection test on a copied catalog deferred in 5.61 seconds, then saved after unlock.
- animal_review_routes.py: unavailable Type features remain uncertainty rather than incomplete source proof. No invented animal support, discovery or positive Type. Reserve point-tracking capacity for all native body anchors before optional foreground clouds. Under resource pressure, a detector box overlapping a unique native body by at least 80% at the same original frame reuses that native trace. Preserve every detector/native observation and its original pixels. Keep the 64-route portable cap, all source bounds, and all-pairs separation vetoes.
- animal_route_runtime.py: schedule bridge inference from outer endpoints of established paths while retaining every native observation and competitor. Keep the 16-endpoint, 48-frame and timeout bounds. Nineteen crops on three established paths no longer automatically suppress useful gap inference.
- route_species.py: on an already associated multi-crop path, two distinct clear source times can correct repeated detector Type mistakes using independent confirmed Type references. Require score >= .75, margin >= .3, second independent similarity >= .55, quality >= .2, distinct JPEGs and at least half a second separation. Useful opposing evidence, Person vetoes, tiny parts, weak references, repeated images and repeated times cannot supply this correction. No names or individual identity labels enter it.

Native preview format, generated JPEG85 format and exact pixel/geometry checks remain intact. No weights, dependencies, camera settings, image brightness/contrast adjustment, or excluded-feature flags changed.

## Regressions and controls

83 Windows regression tests passed against the exact saved repository source; five existing Type-learning tests passed on Pi. New portable guards cover real busy locks, deferral/recovery, later human edits and exclusions, batch stopping, unknown-Type source scans, frontier bounds and Type correction safeguards. The full-schema lock integration test also passed.

Final Pi source replay/publication and one-confirmation tests passed on five copied older controls using frozen galleries and saved detector evidence:

| Clip | Animal crops | Animal confirmations |
|---|---:|---:|
| 263120406 | 3 | 2 |
| 263120407 | 5 | 3 |
| 263140319 | 8 | 2 |
| 263300005 | 3 | 1 |
| 263300050 | 8 | 3 |

Those controls contain 27 animal crops and require 11 confirmations, saving 16; source separation matches saved actor annotations. The four Person crops in 263120406 are retained separately and were not included in animal confirmation totals. The quality script retains an out-of-scope empty-control review list; those empty controls were not retested today. These older controls reused detector evidence, while both new failure clips completed full fresh inference.

Combined original animal-crop baseline: 47 crops -> 14 animal/uncertain-animal confirmations, saving 33. The four new Water Bowl views are additional pictures on an existing card; they do not add confirmations.

## Validation history and limits

The first repaired Water Bowl pass completed but had three cards; a later bridge attempt hit 65 routes and was correctly rejected. The final candidate resolves that limit through trace reuse rather than increasing it. A recovery harness had an encoded-detail serialization error; decoding those test details correctly fixed the harness, with final full-client fresh inference and normal coordinator acceptance providing the decisive evidence. No original manifest, video or reference source was overwritten.

These are correctness tests under existing load, not a clean speed benchmark. Extra bridge/Type work has a cost; do not compare successful complete analysis directly with a previously failed early exit or claim a throughput gain. A final packaged Windows/Pi load check and release version/manifest preparation remain before any deployment. After that, resume whole-clip CPU work on 263310107 and 263310105. Live failed jobs remain untouched pending deployment/requeue authorization.

Full private evidence is retained in C:\Users\DanSu\Documents\Codex\2026-11-03\good-morning-sage-can-x20\work\overnight-20261128: baseline/, candidate-manifest.json, repository-tests.json/log, learning-integration.json, pi-final-controls/, both clip folders and validation-final/. Live baseline remains C1.2.123 / H1.0.51 / W1.1.77, commit de971cf99741b1536c078437da32989071bc415a. Back Door troubleshooting remains deferred at Dan's request.
