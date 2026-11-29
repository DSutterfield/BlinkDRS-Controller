# Lola recovery — November 29, 2026

Offline task: recover Lola on the rack in 263320242 and verify one confirmation per animal, without changing three live PC slots or enabling automatic zoom, shadow adjustment, or the 35931 motion-presence fallback.

## Change

The ordinary full-frame and context detectors missed Lola's compact rack pose. A bounded optional orientation search schedules the existing detector around up to four unexplained compact dark shapes allowed by the saved camera zones. Shape, darkness, or motion never establishes an animal. Two separate detector observations and independent Cat/Dog evidence from original crop pixels are required. Type scoring stops at the first accepted answer. The rotated views locate boxes; published crops retain unaltered original frame pixels. The original detector labels remain in the proof.

Search is limited to 48 detector calls, three source times, two context sizes and two orientations, with an atomic 90-second budget. Reflected border pixels cannot establish a body. This adds no models or dependencies. `route_oriented_locations` defaults off; only the private test configuration enables it. It is distinct from the three excluded features, which remain off.

A fresh Bella-only negative control found a tiny weak ordinary detector singleton on the wall, unrelated to the new search. A separate source-stage guard requires corroborating evidence for weak, tiny, unchanged one-frame candidates. Strong, larger, moving, repeated, independently detected, human-confirmed, and identified crops remain protected. Existing source omission validation is unchanged.

## Ground truth and validation

263320242 contains Stubby (Dog), a black/tan Dog, a white/brown Dog, a cream Cat, the bucket tabby Cat that walks right near the end, and Lola (Cat) on the left rack. Dan supplied the disputed Type/animal annotations. Every published crop was inspected before recording physical group membership. 263300005 contains only Bella (Cat). Older controls are 263320091 and 263320110.

Candidate C1.2.129/H1.0.57, animal-route-replay-v5, 170 runtime source pins. Not committed, packaged, installed, or deployed in this task. Saved source matches the frozen private test source. Prior working files are backed up under work/lola-rack-20261129/before-working.

278 regression tests pass: 273 route, Type, transfer, helper and new focused tests, plus five original SQLite learning tests. The latter use the original SQLite fixture setup because HTTP test dependencies are absent in the helper runtime; no HTTP test is claimed.

An earlier 169-pin fresh full pass recovered Lola but produced two Cat cards in the Bella-only negative control. That negative result was rejected, not counted as a pass. The final 170-pin fresh analyses and native Pi confirmations passed. Main clip packet bytes match the preceding successful six-animal run exactly; the Bella-only false card is absent. Both older controls used recorded neural evidence with the final source replay; no fresh inference claim is made for them. The first private Pi harness attempt lacked its output directory; diagnostics were retained and only that private validator was restarted after creating the directory. No live service restart occurred.

## Deployment boundary

No live requeue or human review changes. No new performance or sustained-load claim. A later packaged Windows app/controller check and explicit controlled-deployment authorization are still required. Future deployment must deliberately carry the tested feature setting and matching hashes to both PC and Pi standby; merely copying default-off source will not enable Lola recovery.

## Final result

| Clip | Animal crops | Cards / confirmations | Check |
|---|---:|---:|---|
| 263320242 | 24 | 6 | Fresh full inference: three Dogs, three Cats including Lola |
| 263300005 | 3 | 1 | Fresh full inference: Bella only, false background absent |
| 263320091 | 13 | 4 | Older source-replay control: one Dog, three Cats |
| 263320110 | 16 | 3 | Older source-replay control: two Dogs, one Cat |

56 animal crops require 14 confirmations, saving 42 compared with confirming each crop. In 263320242 specifically, six confirmations finish all six animals, saving 18 compared with its 24 crops. This compares per-crop work, not a measured change in the currently deployed UI.

The native Pi Coordinator accepted all four copied results. Every stored source-key group and Type exactly matches independently inspected physical membership. Each group received a different synthetic named identity in a private review copy: one confirmation finished all its members, other rows and original JPEGs stayed unchanged, and accepted-path rescoring was zero. Duplicate submission was idempotent. A forged omission of a whole real Dog was rejected. No identity training or review was written to a live catalog.

Fresh final full-analysis timings were 550.390 seconds for 263320242 and 167.672 seconds for 263300005. These are isolated correctness runs under ongoing live work, not a paired speed/CPU comparison or sustained-load claim. The main orientation pass retained two detector observations and produced one original-pixel Lola crop at about 0.97 seconds. The Bella orientation pass retained none.

Live postflight verified installed C1.2.128/H1.0.56 and all 162 deployed runtime hashes unchanged, the same three worker PIDs and supervisor, unchanged PC/Pi helper configuration hashes and standby policy, no live service restart, reachable Cloud, idle Pi standby with no model process, and all three excluded flags off. Private validation completed and exited. Source remains offline C1.2.129/H1.0.57; the packaged Windows/controller check is the next release gate.
