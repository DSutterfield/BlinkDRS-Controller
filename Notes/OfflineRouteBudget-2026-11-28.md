# Offline route-budget fix — November 28, 2026

PASS on copied 263320183 on both Windows controller code and the Pi, plus five older dog/cat crossing and shadow controls. Nothing deployed, committed or requeued live. Production remains C1.2.124 / H1.0.52 / W1.1.77 at commit 9fae2bd. Three PC slots and Pi standby unchanged; automatic zoom, shadow adjustment and the 35931 recovery fallback OFF.

## Result for 263320183

Dan confirmed two dogs and one cat, plus the visible person. All 16 original crops are retained: 13 animal crops and three Person crops. Three additional real dark-dog views were recovered within its existing review path. Published result:

| Individual | Final crops | Confirmations |
|---|---:|---:|
| Light dog | 5 | 1 |
| Dark dog | 7 | 1 |
| Black-and-white cat | 4 | 1 |

13 original animal crops -> 3 confirmations: 10 saved (77%). All final animal crops have correct Dog/Cat typing. All 19 published crops were visually checked and annotated; no unassigned/background card or mixed-animal path. The three Person crops remain separate and unchanged. Their pending review correctly prevents the whole clip from being marked reviewed merely by completing animal confirmations.

Each normal assign_identity call confirmed exactly its actor's path, preserved every other detection row and JPEG, and did not restart scoring. Repeated reads kept confirmed paths and labels stable. Tests used Unknown Dog/Cat confirmations without guessing individual names; these checks establish physical path separation and Type, not automatic name accuracy.

## Changes

- Reserve every original animal anchor before allocating optional point traces. Diversify remaining seeds in space/time, keeping every original proposal in the source inventory. This clip selects 51 supplemental seeds plus 13 animal anchors = 64 routes; 12 optional seeds are skipped. The portable route cap stays 64, legacy cap 48; source and time bounds remain intact.
- Prevent overlapping alternate detector views from creating duplicate conserved births at one frame. The joint four-path/eight-observation bounds remain unchanged.
- Recover an unassigned crop through independently repeated fresh body boxes when point/weak-location cues strand it. Do not detach established siblings, contradict independently separated primary paths, or bypass unresolved-crossing checks in the alternative association.
- Reconnect established paths across a short absence at the same camera edge only with an independent clear return view, two earlier photographs, correct Type, a strong margin over every other observed animal, no simultaneous separation conflict, and at most 16 members. No names are used. The light dog's 8.682-second left-edge absence passes with similarities 0.774/0.531 and competitor margin 0.278.

Source changes: animal_review_routes.py, animal_vector_links.py, cat_vector_tracker.py, route_fragment_attach.py. New tests: tests/test_route_seed_budget.py and tests/test_route_reentry.py. No runtime dependency or live settings changes. No source-pixel, geometry, JPEG, feature-model, hash, reference, publication or tamper guard relaxed.

## Verification

110 focused Windows regressions passed, covering allocation, duplicate births, re-entry, lookalike competitors, confirmed/weak sources, source validation, typing, crossings and membership. With the real clear returning-dog feature withheld, re-entry abstains and leaves owners unchanged; original pixels are unchanged in this negative probe.

One full fresh detector run on copied input succeeded after the allocation repair. Final association changes were tested by rerunning that same fresh detector evidence and original pixels, with ordinary controller source replay and publication on both platforms. All four changed modules act in the post-detection route phase for the enabled Animal Review Routes pipeline. This is not a final packaged Windows app/load test and not a speed benchmark. Pi publication/replay of this clip took 139.227 seconds under an isolated 150% CPU quota / 3 GB RAM limit, below the existing association deadline; duplicate submission was idempotent.

| Older control | Animal crops | Confirmations |
|---|---:|---:|
| 263140319 | 8 | 2 |
| 263120406 | 3 | 2 |
| 263120407 | 5 | 3 |
| 263300005 | 3 | 1 |
| 263300050 | 8 | 3 |

All five passed final-source Pi replay/publication, correct Type, exact annotated memberships, one confirmation per animal, unchanged other animals/JPEGs and no rescoring. Combined with 263320183: 40 original animal crops -> 14 confirmations, saving 26; 43 final animal crops including three recovered views. Person crops are excluded from these totals.

Initial test harness issues were corrected before counting passes: a video symlink violated the private archive boundary (replaced with a regular copy); diagnostic serialization could not pickle frozen reference rows (copied immutable row values for diagnostics); detail replay restored its normal geometry fields. Source guards stayed active. Final passing evidence is separate from earlier diagnostic/partial runs.

## State and next step

All isolated model processes and test units stopped. Live 162 installed hashes, helper configuration, same three PC worker PIDs, controller/identity/standby services, Cloud health and excluded flags verified unchanged. Human reviews and production catalogs were never reset or replaced. Source versions remain the deployed baseline because this candidate stays offline and uncommitted.

Next: stamp the candidate versions/dates and run the packaged Windows app / Pi controller load check with three isolated slots and normal recording/review load before recommending deployment. Preserve Dan's later reviews and avoid bulk requeueing. The prior day-of-review observation and offline CPU work on 263310107 / 263310105 remain future tasks. Back Door live-view troubleshooting stays deferred.

Evidence: validation-final/263320183/{transfer,confirmations,sources}.json; edge-negative.json; reopen-check.json; repository-tests.json; postflight.json; ../route-budget-main-20261128/evidence/{main,controls}/; ../route-budget-final-20261128/manifest.json. Original source inputs, reference galleries, models and photographs remain private test artifacts and should not be committed.
