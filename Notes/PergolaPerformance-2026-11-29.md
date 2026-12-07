# Offline Pergola performance — November 29, 2026

**PASS: 263320241 retains the same eight original crops and three separate paths, with 21% less elapsed time and 23% less worker CPU time. Not deployed or committed.**

## Fresh matched-input comparison

| Metric | Previous recovery C130/H58 | Optimized C131/H59 |
| --- | ---: | ---: |
| Full analysis, including model startup | 837.937 s (13m58s) | 659.610 s (11m00s) |
| Worker CPU, summed across its threads | 1589.578 CPU-s | 1225.672 CPU-s |
| Added detector-search calls | 1218 | 849 |
| Added detector-search elapsed time | 505.875 s | 347.891 s |
| Original crop JPEGs / physical review paths | 8 / 3 | 8 / 3 |

Elapsed time fell 21.28%; worker CPU fell 22.89%; 369 fewer detector calls is a 30.30% reduction. These are two serial fresh full analyses on the same copied video, reference snapshot, zones, models, cache starting snapshot, thread settings and flags while three live PC helpers and normal recording/reviews continued. Both manifests and all non-path/non-version configuration fields match. Live load can vary; this is not a sustained throughput benchmark. Worker CPU excludes decoder subprocesses. The decoder path is unchanged, and startup is included in both full-run measurements. The baseline is the previous **offline recovery candidate**, not the currently installed C129/H57 analyzer that missed this activity.

## Optimization

Small, low-detail foreground fragments first receive one ordinary middle-scale neural-detector view. An actual proposal, even weak Cat/Dog support, or weak Person support restores the full scale/angle search. Substantial foreground guides still receive the complete search immediately. This changes search scheduling, not any detection, species, identity or Person corroboration acceptance threshold.

Exact duplicate views are reused only within one immutable clip analysis, keyed by original frame index, exact source rectangle and angle. No cross-frame result reuse can manufacture independent Type votes. All original temporal refinement scales and angles remain in place around detections, preserving clearer crops and contrary Type evidence. Frame coverage, source pixels, source/tamper checks and the NN models/libraries are unchanged. No new dependency or model was downloaded.

The new statistics field in cat_proposals.py is used only to decide whether more search views are worth running. NN scores and ordinary detector outputs are not rewritten. BLINK_DISTANT_SUBJECT_SEARCH remains an opt-in source-default-off feature and was enabled only in private tests. It still runs only when the preceding analysis supplied no subject observations.

## Coverage and confirmation tests

The optimized full run produced four Cat crops, three Dog crops and one Person crop. The fresh unchanged baseline, the earlier visually checked recovery packet, and this optimized packet have the same source keys, Types, path memberships and **byte-identical original JPEGs**. No clearer crop was sacrificed for speed.

The actual optimized packet was independently accepted by private native Windows and Pi Coordinators. Both stored one Cat card, one Dog card and one separate Person card. One named confirmation finished its own path; the alternative Unknown Cat/Dog/Person confirmations also preserved Type and completed their own paths. Other rows and JPEGs remained unchanged, accepted paths were not rescored, and review pending cleared only after all subjects were confirmed. This means three confirmations for eight crops, saving five. Real-world names were not inferred by this test.

300 selected checks pass against the frozen candidate and copied repository source. Pi ran the same 300 checks: 298 passed and two Windows-only process checks were skipped. Actual optimized-packet tamper tests rejected Dog relabeled Cat, a Cat inserted into the Dog path, and replacement Person pixels even when altered consistently in both envelopes. Pi's private replay used the existing required FFmpeg 9 renderer, one private CV thread and nice 10; no live service configuration changed.

These are full Windows inference and native Windows/Pi handler checks, not a new packaged Windows UI or three-isolated-slot sustained load check.

## Preservation and next work

C1.2.131/H1.0.59 is saved uncommitted in the controller working tree. The four runtime changes from C130 are cat_proposals.py, distant_subject_search.py, pc_helper_background.py and release_info.py, plus the expanded regression test. All 171 runtime files match the frozen tested candidate. Windows app source remains unchanged.

Live remains C1.2.129/H1.0.57/W1.1.77. PC supervisor 20636 and workers 20728/20716/3588 are unchanged and alive; all 170 installed source pins and helper configuration match the pretest state. Pi DVR 1039968, identity 1039994 and standby 1040473 are active with zero restarts. Standby is idle, model_process_started=false, and policy/configuration hashes are unchanged. Automatic zoom, shadow adjustment and the 35931 recovery fallback remain off. Original 263320241 was not changed or requeued. Private test processes have exited. No live reviews, identities or recordings were modified.

**Keep offline.** The recovery is still expensive. Before deployment, test broader distant-animal/empty-shadow cases and older crossing controls, then the packaged Windows/Pi and three-isolated-slot load gate. This single-clip comparison does not establish a general recall rate or production backlog improvement. Further reductions should focus on the remaining broad search cost while retaining uncertain subjects and complete refinement evidence.

Bounded evidence: experiments/perf-263320241-20261129/evidence. Full private artifacts and frozen baseline/candidate: work/perf-263320241 in the current Codex workspace. Video/reference databases, model assets, packets and crop images remain outside repository evidence.
