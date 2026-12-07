# Offline deployed-source test — 263320241

**Coverage FAIL: the deployed code still misses the person, Cat and Dog. One confirmation per animal is not verified for this clip.** No product fix, live requeue, review, deployment, helper change or commit was made.

## Ground truth and inputs

Pergola, November 28, 2026 at5:13:58 PM CST,15.04 seconds,452 frames,1920x1080. Dan confirmed the light animal around the chairs is a Cat and the black-and-white animal left of the bins is a Dog. Person is separate. These two animals are the explicit coverage controls; their individual names were not assumed.

Original live analysis completed November28 at23:32:13 UTC with zero appearances under animal-route-replay-v4. Original media SHA25659c83d0d4443715352d5e2b112f6a9f8f5c727932737e54a85a30e48d132c7df. A read-only copy preserves the original video, metadata and saved motion zones. The fresh test freezes all170 deployed C1.2.129/H1.0.57 runtime source files, existing verified model assets/CPU libraries, and a copied current reference-only snapshot. It uses the current deployed flags, original pixels, private caches and no live queue/transport. The three excluded features stayed0. No new dependency was downloaded. One low-priority isolated model ran in addition to, without reconfiguring, the three live PC workers.

## Fresh result

The unmodified deployed analyzer completed in368.516 seconds including model startup and private reference preparation. It produced **zero observations**, as did the old result. The sampled base detector returned no accepted detections in any of18 sampled frames. Source decoding completed without a video-error result. Sampling spans the visible activity; this is not explained by activity falling only between the regular samples.

The bounded recovery audit reports0 routes,0 native anchors and0 supplemental candidates. Its search made218 inference calls in86.375 seconds, including48 oriented-location calls guided by four compact motion/shape guides; that pass produced0 qualified observations in22.188 seconds. Shape guides are not animal evidence and were not promoted into invented animal cards. Background rejection list was empty.

## Diagnosis and practical limits

The visible Person and both animal locations lie in enabled cells of the **original saved mask**. The broader trace includes legitimate off-zone rejections, but blanket zone exclusion does not explain this miss. The error occurs before linked cards can help: the normal detectors and bounded discovery supply no qualified subject observations, so there are no animal paths to reconnect.

Independent fixed-region diagnostics used the same existing detector weights and original pixels, not automatic Possible-ID zoom or shadow adjustment:

- Full-scene SSD diagnostics at2,7 and14 seconds found no Person/Cat/Dog proposal at the compiled0.29 candidate floor. The normal main pass also returned no accepted base detections across18 frames.
- The YOLO full scene and a wider diagnostic region supplied no animal proposals at its0.10 proposal floor. A wider region around7 seconds produced a Person score0.8408, below the additional Person consensus gates required by the normal pipeline.
- On a manually selected320x320 Person region, the SSD detector found Person0.9447. This confirms a scale/context weakness for the Person; the current base detector deliberately does not accept Person detections from its ordinary corner views, and the separate corroboration route did not recover this case.
- A manually selected320x320 Dog region at14 seconds produced one YOLO Dog proposal0.30965 with a native box about22x29 pixels. That is diagnostic weak location evidence, not a proven whole-clip Dog path or accepted identity. SSD in that same manual region found no accepted Dog.
- The manual Cat regions at2 and14 seconds still produced no qualifying Cat proposal; raw Cat maxima were about0.00563/0.000497 for those regions. SSD in the2-second region also found no accepted Cat. Consequently a simple increase in viewing scale does not establish a Cat recovery. The exact image/model reasons for this Cat's weak response remain unresolved; lighting or blur alone was not proven as the cause.

These manual regions were selected to diagnose the failure only. They were not inserted as detections, used as automatic tracking endpoints, or treated as a passing recovery.

## Review-path verification

The copied result was accepted by an isolated native Coordinator and stored with job state done and **zero real detections**. Its virtual Unknown Motion presentation is not an animal observation. Expected animal cards:1 Cat +1 Dog. Actual animal cards:0. No animal confirmation can be exercised from this output, and no synthetic empty-path confirmation was called a pass. The confirmation test records coverage_passed=false and one_confirmation_per_animal_verified=false.

Two diagnostic harness issues were corrected without changing product source: the isolated ORT vendor folder layout and a private lease duration exceeding the existing1800-second maximum. After native acceptance, the harness was adjusted to distinguish the virtual zero-ID Unknown Motion placeholder from real evidence rows. These are test-harness issues, not the cause of the original or reproduced zero-detection result.

## Preservation and next work

All170 private source files still match installed runtime hashes. Live PC configuration hash, supervisor PID and all three worker PIDs are unchanged and alive. Pi DVR1039968, identity1039994 and standby1040473 remain active with zero restarts; configuration/policy hashes and excluded flags match the pretest state. Standby remains idle with model_process_started=false. Original263320241 job/detections/updated timestamp remain unchanged. Private test processes have exited. No live human confirmations, identity training or catalog writes were performed.

Recommended next offline work: small/distant-subject discovery for Pergola, using the manually observed Cat/Dog only as held-out coverage truth. Find independent automatic Cat location evidence, recover the Dog without admitting vegetation, then require one Cat path and one Dog path before testing confirmations. Person recovery needs the corroborated small-Person route as a separate check. Reconnecting paths cannot fix absent observations. Keep three live PC slots, Pi standby and all excluded settings unchanged; do not requeue the live clip as if this were fixed.

Evidence: results/analysis.json, detection-audit.json, probe.json, probe-small.json, probe-ssd-roi.json, confirmations.json; ground-truth.json, source-manifest.json, live-pc-after.json and live-pi-after.json. Videos, reference snapshots and model libraries remain private workspace artifacts, outside repository evidence.
