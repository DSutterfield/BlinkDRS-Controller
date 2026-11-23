# Duke stored as Unknown Person — 2026-11-22

Request: investigate unverified Back Door crops containing Duke (Dog) that bAI calls Person. Preserve actual Person detection, individual identification requirements, and reduction of repeated confirmations through path tracing.

## Evidence

Read-only review of 640 unconfirmed Back Door Person crops found 50 clear Duke crops across 34 recordings using Type retrieval followed by visual inspection. These retrieval rankings are similarities, not calibrated probabilities or final Type decisions. No catalog labels or human confirmations were changed during diagnosis.

Fresh controller 1.2.110 native analysis reproduces Person errors in 37315 at 0.351 and 1.054 seconds and 37298 at 29.20 seconds. These are original SSD Person proposals without a face or independent Person consensus. Whole-crop DINO Type evidence favors Dog, supported by independent confirmed examples, but the independent animal detector locates only part of Duke. The existing correction requires whole-object overlap, so these remain Person and are excluded from animal path tracing.

Some stored errors are historical: fresh 1.2.110 analysis already corrects Duke's stored Person crop in 35983. Do not credit a new change with fixing that crop. That recording includes an actual person and is a mixed-scene control.

Larger detector context alone did not fix the reproduced errors. Independent Faster R-CNN detail views also failed the existing whole-object criterion. Simply reducing overlap would allow a pet beside a person to relabel the person.

## Candidate

Retain the existing whole-animal correction, face veto, Person-consensus veto, and initial Type evidence thresholds. Add a constrained fallback for partially localized animals: two independent animal reference similarities must separate from the nearest Person reference; disjoint upper and lower halves must each favor the same animal Type over Person; and an independent animal detector must locate a substantial animal region predominantly inside the original box. Search larger original-pixel contexts only after this spatial evidence passes. Do not create identity matches or detector votes from the correction.

In isolated native replays, the reproduced Person errors in 37315 and 37298 become Dog. In stored-crop diagnostics, all 50 crops passing the initial animal Type threshold are visually Duke; 45 also pass the additional distributed semantic check. This is a diagnostic coverage result, not proof that all 50 will be corrected in full source-frame analysis. Five crops need source-context or temporal follow-up if they remain wrong after fresh analysis.

## Validation status

The initial candidate passed full comparisons on six clips and 25 negative background scenes per variant. Real people, including crouching and back-facing views, retained identical labels, crops, features and groups. False Person labels disappeared in 37315 and 37298; each dropped from three confirmation units to two. An uncached Pi run and controller replay of the PC path evidence passed; one ordinary Dog Type confirmation affected four linked views in a disposable catalog, with no named identity or identity training samples.

Additional upright/side cases 37150 and 34812 finished native analysis with Dog labels throughout, but 34184 retained a Person appearance at 0.99 seconds. Installation was held. The same part of Duke is localized by SSD as Dog at 0.453 and YOLO as Cat at 0.542; neither alone meets the existing correction floor. Whole-crop evidence strongly supports Dog, while the upper half favors Cat and the lower half Dog. Requiring the same species in every body part confuses species with animal presence.

The revised candidate retains the initial correction and adds a separate two-engine animal-presence path. Two approved detector engines must each locate the same substantial, mostly-contained animal part at their existing proposal floor of 0.4, with overlap at least 0.5. Original source classes and detector engines are retained; corrected Person proposals and body-location-only proposals cannot supply animal votes. Both disjoint halves must favor an animal over Person, and whole-crop evidence still decides Cat versus Dog with the original strong Type requirements and separation from Person references. A face or Person consensus always vetoes correction. This produces no synthetic species-consensus votes and changes no individual identification requirements.

The second candidate passed all seven full comparisons and 25 backgrounds, with 254 regressions (two existing Windows-specific skips). Clip 34184 finishes with four Dog views in one certified path requiring one confirmation; its PC evidence replay and disposable-catalog one-action confirmation passed on the Pi. Installation remained held because a refreshed current-catalog review found another error in 37879.

In 37879 at 4.38 seconds, original-pixel Type evidence favors Dog (score 0.970, second independent similarity 0.683 versus nearest Person 0.455), without a face or Person consensus. YOLO cannot locate the animal confidently. However, the already-computed detail cache contains an independent whole-Dog detection at confidence 0.940 and overlap 0.899. The Person correction never consulted that cache. The final candidate reuses only genuine Cat/Dog whole-object evidence from the independent Faster detector, retaining the existing 0.6 confidence and 0.5 overlap floors. It excludes body-location-only proposals, corrected Person source classes, and an identical or unknown originating Person engine. It creates no extra species votes and needs no new model or inference pass.

The final full replay of 37879 has six Dog views in one certified path requiring one confirmation. Controller replay on original Pi pixels and one-action confirmation of all six views passed, preserving crops and adding no named identities or training rows. Clip 34184 still finishes with four Dog views and one confirmation. All 264 regressions passed (two existing Windows-specific skips). The eight full comparisons and uncached Pi acceptance remain in progress; production installation and retrospective reanalysis have not occurred yet.

The refresh contained 11 additional Person crops: ten actual people and one clear Duke crop. The reviewed error list therefore contains 51 crops across 35 recordings. Scheduled retention subsequently expired 34164, 34181 and 34184; their production rows were not recreated. A read-only cleanup dry run finds 44 still-unconfirmed error crops across 32 current clips. Regression copies retain their original checksums and are isolated from production retention. The configured retention policy is unchanged.

Frozen evaluation inputs exclude selected recordings and their five-minute neighbors from Type reference evidence. Frozen Type examples match the preceding validated reference snapshot. No named identity matching or teaching rows are used in evaluation. Original recordings remain unchanged, including any corrupt final frame for which the existing decoder uses a verified prefix.

## Controller path timing follow-up

The eight final PC comparisons passed, including all real Person controls and 25 negative backgrounds without a false animal. The uncached Pi native run independently produced the same six Dog crops in 37879, with matching keys and JPEG checksums. Its path association reached the existing 90-second limit and safely returned unlinked native detections. This was a failed acceptance gate, not a successful installation.

Focused association diagnostics reached the limit at 90 and 180 seconds. At 240 seconds the same spatial and appearance rules completed and linked all six views. The revised runtime changes only the association allowance to 240 seconds, for both ordinary association and the existing moving-gap retry. A byte comparison verifies every other runtime byte matches the frozen installed baseline. Confidence, source-pixel checks, separation of different animals, and individual identification requirements are unchanged. All 267 regressions pass, with two existing Windows-specific skips.

A fresh Pi route collection and association passed from the checksum-bound uncached Pi native checkpoint, using fresh Pi proposals rather than PC proposals. Collection took 444 seconds and association completed in 225 seconds. All six Dog views form one certified path. Controller replay of this Pi-generated packet and disposable-catalog confirmation passed: one Dog Type confirmation covered all six views, preserving original crops and adding no named identities or identity training samples. Production remains unchanged while the final runtime replay checks finish.

## Installation

All eight final runtime replays passed, preserving Type labels, original crops and path groups from the successful recognition candidate. The final release gate also verified frozen production source, the 267-test suite, negative backgrounds, real Person controls, Pi-native tracing and isolated confirmation.

Controller 1.2.111 (2026-11-22) and identical shared PC inference files are now installed. About BlinkDRS was verified through the actual view: Windows remains 1.1.76; controller displays 1.2.111 and the correct date. Both Pi services are active and all 150 helper source pins match. Both PC workers were restored to the previously enabled preference. Backups contain the previous files and configuration. Human-confirmed evidence, profiles and existing path memberships had identical hashes across the cutover. Two interrupted PC jobs and two interrupted local jobs were returned through the ordinary queue.

An additional visual review of 41 newer unconfirmed Person crops found real people throughout and no additional Duke mistakes. Retrospective cleanup is backing up the catalog before queueing only the remaining available, unchanged unconfirmed error cases; its actual results still need verification. No direct relabeling, forced confirmations, identity-profile changes or training operations are part of this cleanup.

## Retrospective audit and final follow-up

All 32 selected, available recordings completed ordinary reanalysis under 1.2.111 without a failed job. The surviving recordings retained their original checksums. Visual review of every resulting Person crop found six remaining Duke errors: 34422, 35289, 35992, 37183, 37315 and 37785. The other Person crops depict people. Cat and Unknown outputs were also inspected; uncertain fragments and background crops were not forced to Dog. The three previously expired recordings were not restored and retention remains unchanged.

The remaining failures exposed two additional restrictions: a single-frame Person proposal never reached the late animal check, and Type correction was rejected unless it also produced exactly one enlarged path. Type recognition and path linking need separate acceptance decisions.

The follow-up preserves the entire installed per-frame Person classifier byte for byte. Native analysis adds only a remembered veto: any detected face feature or independent Person consensus in any hit vetoes late correction, even if the selected crop lacks that evidence. No identification features, model weights, name matching, profile rules or quality requirements change.

Late correction first requires a unique, already source-bound animal path with at least two independently accepted original animal views. Nearby crop overlap guides the source search; it supplies no species vote. Every sampled source view of the suspect track is reread from the original recording, checked for a face, and compared against independent Cat, Dog and Person Type references. The canonical source view also requires a genuine independently detected animal in fresh detector context. Person-derived and body-location-only guesses cannot provide this corroboration.

A provisional Unknown observation never votes for a species. Ordinary motion/Type recovery must resolve it. Every original observation, crop, identification feature and source geometry must survive unchanged; all other Type labels remain fixed. Linked corrections can only join their assigned existing animal path, never another previously separate path. Recomputed partitions may remain separate, but the number of confirmations cannot increase. Clear independent source Type evidence can establish Dog without inventing a physical link or an individual identity.

The final outstanding view in 34422 illustrates the mismatch: source Type scores favor Dog 0.614 over Person 0.194 and Cat 0.192; independent Dog matches are 0.690 and 0.632 versus nearest Person 0.492 and Cat 0.551. Fresh Faster context independently detects the whole Dog at 0.9997 confidence. The late Type rule now accepts clear aggregate separation with two separated independent references, while the ordinary Person classifier retains its original thresholds.

The final staged source passes all six exact published-crop comparisons:

| Clip | Confirmation units before | After |
| --- | ---: | ---: |
| 37785 | 2 | 1 |
| 37315 | 2 | 2 |
| 37183 | 3 | 3 |
| 35992 | 5 | 4 |
| 35289 | 3 | 3 |
| 34422 | 3 | 2 |

These counts describe the fresh isolated observations, including other subjects and unresolved fragments; preserved confirmed or already-resolved production rows may be additional. Every reviewed Duke error is Dog, without dropping an awkward view. Clip 37785 retains four Dog crops in one path. Clip 34422 retains five Dog crops in one path. In 37183 the corrected Dog view remains separate where tracing cannot establish a link.

Eight established motion controls retain the original Type labels, crops, features and groups. The final hook independently returns the original objects for all eight, without reaching reference or source inference, even when Person veto metadata is deliberately set false. Four controls contain actual people; two contain both people and dogs. All 41 newer Person crops remain negative for the current animal Type hint. A 640-crop screen selects 50 candidate animals, all previously visually reviewed Duke crops, and no actual person. The 25 previously validated backgrounds cannot enter the new hook without an existing certified animal group.

All 346 regressions pass, with two existing Windows-specific skips. Native stage reuse is explicit: native analysis and identification are unchanged apart from veto metadata; final late-route comparisons use frozen native checkpoints, fresh original source-frame inference and fresh motion recovery.

The matched-source Pi acceptance passed with fresh source Type, face, detector-context and motion checks. All four original crops in 37785 are Dog in one path. Independent controller replay and a disposable-catalog confirmation passed: one Type confirmation covered four Dog views, with no named identities or identity training samples added. All six final PC packets independently replayed on the controller under its actual 180-second replay allowance. A final refresh of 15 additional Person crops found real people throughout; all 15 were also negative for the animal Type hint.

## Installed follow-up and verified production results

Controller 1.2.112 (2026-11-22) and matching PC inference files are installed. Both Pi services and both PC workers are healthy; all 150 shared source pins match. The original enabled preference and other helper settings were restored. About was verified through the actual installed Windows app's view: Windows remains 1.1.76 (2026-11-13), controller displays 1.2.112 (2026-11-22), and API version remains 1. Backups preserve the previous controller/helper files and configurations. Confirmed evidence, profiles and existing path memberships had identical hashes across cutover. Controlled interrupted jobs were returned through the official queue: PC 37978/37979 and Pi 37974/37977.

A separate private catalog backup preceded the guarded six-clip retry. All six completed ordinary background analysis with no failures or recording expiry. Every reviewed original Duke crop is now Dog. Across these recordings, all 39 original crop images are still present byte for byte. The only Type changes are the six reviewed Person-to-Dog corrections; every other Type label is unchanged. The actual Person crop in 35992 retains both its Person label and its original JPEG checksum. Visual inspection of the published 39 crops agrees with these checks.

| Clip | Published Types after reanalysis | Verified path groups |
| --- | --- | --- |
| 34422 | Dog 6, Unknown 1 | five fresh Dog views together |
| 35289 | Dog 5, Cat 1 | three Dog views together |
| 35992 | Dog 8, Person 1 | Dog groups of 2, 3 and 3 |
| 37183 | Dog 4, Unknown 1 | two Dog views together; corrected view stays separate |
| 37315 | Dog 7 | Dog groups of 5 and 2 |
| 37785 | Dog 5 | four fresh Dog views together |

Published totals include retained terminal model decisions as well as fresh observations. Those existing decisions are distinct from human confirmations. All 29 pre-existing confirmed/resolved detections, their crop evidence, identification features and existing labels match the pre-retry backup exactly. Human-confirmed evidence and its paths, profiles, identity samples, Type samples and profile photos also retained identical hashes. All six surviving original recordings retain their checksums. No production confirmations, forced individual names, training operations or retention changes were used to obtain these results.

The remaining partial Unknown view in 37183 and uncertain continuity for its separate Dog view and the separate view in 35289 remain useful follow-up cases. The current correction establishes Type without inventing an individual identification or an unproven path link.

## Source and pending commit

The authoritative controller source is the fingerprint-verified Pi project. The Windows controller checkout still contains the existing queue work and earlier investigation notes; those changes were preserved. Review artifacts contain the complete 1.2.112 Python source, full regression tests/schema, and focused patches from 1.2.110 and 1.2.111. Private catalogs, reference snapshots, credentials and footage are excluded. No commit or push was made.
