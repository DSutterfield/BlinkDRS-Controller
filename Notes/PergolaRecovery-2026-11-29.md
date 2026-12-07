# Offline recovery of 263320241 — November 29, 2026

**PASS on copies: one Cat path, one Dog path, and one separate Person. Not deployed or committed.** The original clip has not been requeued or changed.

## Result and review savings

| Subject | Original-source crops | Review cards | Confirmations |
| --- | ---: | ---: | ---: |
| Cat | 4 | 1 | 1 |
| Dog | 3 | 1 | 1 |
| Person | 1 | 1 | 1 |

Seven animal crops require two confirmations, saving five (71%); including Person, eight crops require three confirmations. Named confirmation and the alternative confirmed Unknown Cat/Dog/Person each finish their own path. Other subjects and JPEGs stay unchanged; prepare_detections is forbidden during each tested confirmation and is never called. Review pending clears only after every subject is confirmed. These are alternative tests on separate copied catalogs, not six actions required from the reviewer. No particular real-world name was inferred for the Cat or Dog.

## Why it was missed and what changed

The deployed C1.2.129/H1.0.57 analyzer completed a fresh copied run with zero subjects in 368.516 seconds. The scene has small, distant subjects; the original saved motion zones include their locations. The original ordinary and bounded detectors supplied no accepted observations for the linker.

Candidate C1.2.130/H1.0.58 adds opt-in BLINK_DISTANT_SUBJECT_SEARCH. Its source default is off. It runs only when the preceding analysis has no subject observations. Original-pixel foreground components schedule bounded local neural-detector views; they never become animal observations. No supplied endpoint, clip number, camera name or hand-picked box drives this runtime search. The same existing verified detector assets and installed libraries are used; no new dependency was downloaded in this task.

Larger bodies require strong independent learned Type support. Bodies under 32x32 pixels cannot override three consistent dedicated Cat/Dog detector observations with a misleading high learned Type score; the rule is symmetric, time-separated, preserves contrary votes and does not grant an automatic named identity to a tiny crop. Actual NN scores are retained.

Review crop bounds are separate from detector body bounds. The opt-in short-cohort linker conserves original foreground points frame by frame, checks reversal at every step, and abstains near competing animals or incompatible established owners. Source admission is rebuilt on the controller; original JPEG bytes, source hashes, native evidence and route memberships remain mandatory. The new Person crop also receives exact source-pixel validation.

The first fresh candidate recovered the Cat and Dog but missed Person. The canonical original-frame foreground mask lost a body guide between adjacent scans. The final candidate carries at most two recent substantial foreground regions into the next detector scan. This is a search hint only. Actual Person publication still requires SSD >=0.85 and Faster R-CNN >=0.95 agreement on at least two source dates. That fixed the fresh Person miss without relaxing either acceptance threshold.

This detector-location search is separate from Possible-ID automatic zoom and from the excluded presence-only recovery fallback. It does not brighten, enhance or shadow-adjust analysis frames.

## Validation

The final **full fresh Windows analysis** of the unmodified 15.04-second Pergola video produced all eight crops, after the guide-carry fix. SHA256: 59c83d0d4443715352d5e2b112f6a9f8f5c727932737e54a85a30e48d132c7df.

The actual fresh packet was accepted by isolated native Coordinators on Windows and Pi. Both stored exactly the same three physical path memberships and the same eight original JPEG byte sequences. The fresh crops were visually checked; the Pi result was matched byte for byte to those checked originals. Windows native acceptance took 39.781 seconds; Pi acceptance took 92.445 seconds with one private CV thread at nice 10. This is a native-handler check, **not a new packaged Windows UI or sustained three-slot load test**.

296 selected regression checks pass against both the frozen candidate and the copied repository source. Pi ran the same 296 checks: 294 passed and two Windows-only process tests were skipped. Actual fresh-packet tamper tests rejected Dog relabeled Cat, Cat inserted into the Dog path, and replacement Person pixels even when replaced consistently in both evidence envelopes. No source check was bypassed.

Two Pi harness setup errors were corrected: the Windows priority helper is replaced by nice on Linux, and the private test now selects the existing deployed FFmpeg 9 renderer instead of the distribution FFmpeg. Both stopped private testing; neither changed live software or required weakening renderer/pixel checks.

## Cost and next gate

The final full copied analysis took **852.391 seconds (14m12s)**, including startup. The new detector search took 542.359 seconds, with 1218 proposal inferences and 6 Person corroboration calls. Concurrent live load varied; this is not a matched throughput/CPU benchmark against the earlier 368.516-second baseline. The added cost is clearly material.

**Keep this candidate offline.** Next, reduce the detector-view cost without losing the three subjects; check empty/shadow scenes and older dog/cat crossing controls, then run the packaged Windows/Pi and normal-load gate before considering deployment. The single-clip result does not establish general crossing or false-positive performance.

## Preservation and saved source

Seven runtime files and the new regression test are saved uncommitted in the controller working tree; all 171 runtime files match the frozen tested candidate. No Windows app code changed. Candidate sources, full packets, videos, reference catalogs and model assets remain in the private workspace; repository evidence contains bounded JSON metadata only.

Live remains C1.2.129/H1.0.57/W1.1.77. PC supervisor 20636 and slots 20728/20716/3588 are unchanged and alive; installed 170 source pins and configuration hashes match the pretest state. Pi DVR 1039968, identity 1039994 and standby 1040473 are active with zero restarts. Pi standby is idle with model_process_started=false. Automatic zoom, shadow adjustment and the 35931 recovery fallback remain off. The original 263320241 analysis/job/detections are unchanged. Private test processes have exited; no live identities, reviews or recordings were changed by this task.

Evidence: experiments/recover-263320241-20261129/evidence. Full private artifacts: work/recover-263320241 under the current Codex workspace. The earlier deployed-source failure report remains historical in Pergola263320241-2026-11-29.md.
