# Offline animal path repairs — November 29, 2026

Candidate **Controller C1.2.129 / helper H1.0.57**, route contract **animal-route-replay-v5**. This is an offline working-tree candidate, not a deployed release. Live remains C128/H56/W77, with three PC slots and Pi standby unchanged. Automatic Possible-ID zoom, shadow adjustment, and the 35931 motion-presence recovery fallback remain off.

## Copied clip results

| Clip | Captured animal crops | Animal paths / confirmations | Saved crop confirmations | Coverage |
|---|---:|---:|---:|---|
|263320091|13|4|9|One Dog and three Cats; all captured individuals separated|
|263320110|16|3|13|Two Dogs and one Cat; all captured individuals separated|
|263320242|23|5|18|Three Dogs and two captured Cats; **Lola on the rack is missed**|

The 52 captured animal crops have 12 physical animal paths, saving 40 confirmations (76.9%) versus reviewing every captured animal crop separately. This is not a measured reduction from the earlier broken path-card counts. This is **not** complete detection coverage: 263320242 contains six animals, and Lola is not in the output. Person crops remain separate and are excluded from this table. The final frozen source passed independent native controller confirmation checks for every captured path. All 52 captured animal crop memberships also matched the physical gold after native publication.

Physical membership was checked from every canonical crop, not just the number of cards. Exact source-key memberships are pinned in `physical-gold.json` and asserted by `check-physical.py`. The first two final packets are byte-identical to the earlier visually checked packets. A prior five-card 263320242 replay still mixed Stubby and the black Dog and split the black Dog; it was rejected. The corrected final4 replay has Stubby4, black Dog3, white/brown Dog4, cream Cat8 and bucket tabby4 source crops, each on its own path.

Dan confirmed that the tan foreground Dog is Stubby; the black-and-white shape on the left rack is Lola/Cat; and the dark animal beside the bucket near 13–14 seconds is the bucket tabby, not the black Dog. A mistaken later Dog interpretation was corrected before accepting the final membership.

## What changed

- Keep the selected 128-Cat Type fitting set and fitted class scores unchanged. Use a separate bounded pool of up to 2048 confirmed Cat examples for independent nearest-reference support. Distinct clips/images, source exclusions, current-clip holdouts and human decisions remain protected.
- Factor mutually independent motion assignments so several distant animals do not exhaust the four-animal ambiguity budget. Preserve the exact competing-group ambiguity rules and duplicate-body constraints; five mutually competing paths still abstain.
- Correct source-specific memberships instead of carrying every sibling of a drifted detector ID into a new path. Use actual original photos, measured motion, source-time body observations, competing animals and all-pairs co-occurrence vetoes.
- Restore native `observed-body` boxes to the final source handoff. They were intentionally removed from supplemental point seeding, but the final handoff also lost them. This caused the isolated graph test and full replay to disagree. The handoff now receives the original body evidence without increasing supplemental seed allocation or modifying the proof inventory.
- Reconnect stationary head/body fragments only in a stable established footprint, with independent saved-photo support, competing-path margins and a time bound. A distant sibling is never pulled along.
- Re-identify a bounded motion interruption only between independently established same-Type groups: gap 3.25–8 seconds, bounded body reach, measured source velocity and a forward motion ray, two distinct original source photographs, clear similarity and competitor margins, unique one-to-one matching, and physical separation vetoes. No positions are invented within the missing interval.
- Quarantine the redundant composite crossing crop in 263320091 from review and identity teaching while retaining every original native pixel in the proof. Both real animals must retain at least two clear source times. The controller independently recomputes the exact omission set and still validates all original pictures; a declaration alone cannot remove a source or a whole animal.

The runtime contains no clip numbers, names, hand-placed endpoint boxes or golden memberships.

## Validation and limits

- **181 route/Type/transfer regressions pass** directly against the saved offline repository source, including25 focused repair tests. Five additional unchanged learning database tests pass using their original SQLite `setUp`, extracted solely to avoid unrelated missing FastAPI/HTTP test imports. No HTTP test is claimed by that adapter. No dependencies or models were installed.
- Clean full-b fresh neural inference completed all three copies. Final4 reuses that freshly generated detector/feature evidence and reruns the corrected motion/source stage against original video frames, validating every native crop. It makes zero new neural inferences. This is **fresh neural evidence plus final source-stage replay**, not a final fresh packaged full pipeline or Windows UI/load check.
- Final4 contains168 pinned runtime files. Source manifest SHA256: `dffcd84199934eeb64dbd923de2bc2f05af1e62155f90abe724117a85523d00f`. Both neural-input and final-source manifest hashes are recorded for each result.
- Native Pi publication, duplicate submission, named one-confirmation-per-path completion, no changes to other animals/JPEGs and zero rescoring passed in a private catalog. All 12 named path confirmations preserved other rows/JPEGs and triggered zero rescoring. The real whole-animal false-omission attack was rejected again under the exact final4 source. Stored memberships were compared with the independent physical gold; the Lola coverage failure remains explicit. The private validation unit exited and is inactive (MainPID0).
- The retained reference databases had schema/cache maintenance after older manifests were saved. All pinned reference rows/policies were verified unchanged before private manifests were rebound to the copied files' raw hashes and sizes. Historical manifests and original videos remain preserved. No live review/profile/gallery rows were changed.
- Duplicate full-a model launches and their timings were discarded. All reported final results use the clean serial full-b evidence. No speed or sustained CPU gain is claimed for this candidate.

## Remaining blocker

**Lola is still not detected in 263320242.** Saved motion zones permit the rack. Ordinary whole-scene and contextual existing-model checks overlook her. A final ordinary SSD 192-pixel whole-scene grid probe at frames 0/29/58/116/232 also produced no Lola proposal before Type filtering; no qualifying source reaches the path linker. Focused manual diagnostic windows are not an automatic recovery: Cat scores remain below.01, with one weak Dog proposal at 29 frames. No hand box was inserted and no threshold was lowered to manufacture a pass. A bidirectional MIL tracker stayed on the bucket instead of following the tabby and was rejected. Foreground color matching also failed under pose/shadow changes and was not added to the runtime.

Keep this candidate offline. The typing/membership repairs for captured sources can be evaluated separately, but complete one-confirmation-per-visible-animal coverage in 263320242 still requires a real automatic Lola detection. A final fresh packaged Windows/Pi review/load check and older crossing controls remain necessary before any deployment recommendation.

## Evidence and resume point

Workspace artifacts are under `C:/Users/DanSu/Documents/Codex/2026-11-03/good-morning-sage-can-x20/work/path-repair-20261129/`; final frozen source, packets, contact sheets and physical membership results are under `final4/`. The independent private Pi folder is `/home/dan/BlinkDVR/.deployment-checks/path-repair-20261129/final4`, unit `blink-offline-path-repair-final4-20261129.service`. Its config is disabled and uses only copied inputs/catalogs. Preserve all earlier diagnostic evidence, but do not promote final2/final3 physical results to passes.

No live clips were requeued, no live helper/service restarted, no app installed, and nothing committed during this repair task. Preserve later human reviews; never restore a test database over the live catalog.
