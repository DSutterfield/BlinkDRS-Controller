# Delivery gaps and short recordings — offline investigation, November 30, 2026

The investigation found a reproducible recorder failure mode and confirmed that some recorded timelines already contain gaps before motion processing. Nothing was deployed, rebuilt or committed. No camera session or Blink Cloud query was started by the tests. Three PC slots, Pi standby and the excluded features remain unchanged.

## Findings

### 1. Back Door has both delayed delivery and gaps in the received media timeline

Re-probed the original retained H.264/MPEG-TS copies, compared them with their remuxed native references, and correlated the existing frame-arrival logs. These are distinct clocks: a delivery pause can be buffered, and a timestamp hole alone cannot establish how much physical activity was missed.

| Retained trial | Largest decoded-arrival pause | Largest native video timestamp gap | Additional evidence |
| --- | ---: | ---: | --- |
| Back Door, incremental relay | 9.522 s | 8.899 s | Audio has a matching 8.897 s gap; raw and remuxed video both contain 5,564 packets |
| Water Bowl | 2.656 s | 2.833 s | Audio gap 2.879 s; raw and remuxed video both contain 7,008 packets |
| Front Door doorbell control | 1.600 s | 0.042 s | Steady video timeline despite bursty arrival; 5,079 packets |
| Earlier Back Door trial | 10.607 s | 5.800 s | Native reference retained; raw TS not retained for this earlier trial |

In the incremental Back Door trial, the raw no-byte interval reached 6.610 seconds and video-read interval 7.609 seconds. Local drain took at most 29 ms, event-loop lag 32 ms, and the relay ended with zero undelivered queue bytes. The earlier Back Door payload-delivery interval reached 10.245 seconds. These measurements put substantial delay before local motion handling; they do not distinguish camera encoding, Wi-Fi, Blink relay/protocol buffering or timestamp-generation problems.

Parsed all complete 188-byte transport packets in the Water Bowl and incremental Back Door raw files. No continuity-counter errors or transport-error indicators were detected; no video packets disappeared between raw TS and reference MKV. Counter checks cannot rule out every upstream loss or clock fault. The Back Door raw file ends with 114 bytes of a partial packet, at the bounded capture ending; the original file is unchanged. No repair or trimming was applied to it.

Offline decoded-frame hashes demonstrate an **8.8-second repeated image run** in the Back Door five-fps output, and a 3.0-second run in Water Bowl. The fps filter can fill a timestamp hole by holding the previous image. Consecutive sampled frame numbers therefore prove consumer-sequence continuity, not continuous fresh camera footage. A near-wall-clock video duration also does not certify that every second contains new images.

### 2. A temporary delivery stall can terminate a recording and still return success

The installed live recorder supplies `-rw_timeout 10000000` to FFmpeg. Its finish path treats a process ending before Stop/the safety limit as `stream_ended`, and accepts a playable MP4 when FFmpeg returns zero. Error text is logged, but a zero-exit read timeout does not itself distinguish a delivery interruption from a normal ending.

Reproduced the command's behavior with a shared loopback stream derived from copied Water Bowl footage. The stream used the existing regular-keyframe/repeated-header policy. Injected a 10.6-second pause without closing the source, after the readers had connected. The same source fed all variants. This is a controlled transport experiment, not a new camera capture or an identity test.

| Installed Pi FFmpeg 7.1.5 experiment | Result |
| --- | --- |
| Current ten-second read timeout | Recorder ended without Stop after 15.960 seconds; source still open; exit code zero despite timeout diagnostics; playable saved file 2.885 seconds |
| Experimental fifteen-second timeout | Survived the pause until the requested Stop at 20.005 seconds; saved file 16.902 seconds |
| Stop at eight seconds, during the pause, fifteen-second timeout | Required another **9.189 seconds** to end; saved file duration 14.221 seconds |

The Windows FFmpeg 9.0 replay independently reproduced the early end with the current timeout, and an 8.422-second Stop delay with the larger timeout. File durations differ between builds/pacing/resource environments. The useful result is the failure mode, not a cross-platform performance comparison. The Pi verification used a temporary low-priority scope capped at half of one CPU core; normal services/helpers were not modified.

**Do not deploy a simple timeout increase.** It helps the session survive one pause but leaves Stop waiting on blocked input and does not restore footage absent from the source. This provides a plausible mechanism for some early-ending recordings; it does not retrospectively attribute the four retained manual-stop clips to that timeout.

### 3. Retained short manual recordings are a separate timing issue

Read the original catalog/manifests and matching retained application logs, and probed copied MP4s:

| Clip | Camera | Recorded wall interval | Saved file duration | Difference |
| --- | --- | ---: | ---: | ---: |
| 263290001 | Front Door | 11.285 s | 10.880 s | 0.405 s |
| 263240080 | Back Door | 8.020 s | 7.680 s | 0.340 s |
| 263230157 | Water Bowl | 8.030 s | 7.872 s | 0.158 s |
| 263230101 | Water Bowl | 8.017 s | 5.824 s | **2.193 s** |

All four say `manual`; none reached the 150-second safety limit. Their saved video packet timelines are continuous at their respective 15/24/30 fps cadences. Video starts 0.212–0.583 seconds after the earliest saved audio timestamp. Their logs contain decoder-setup/PPS errors consistent with joining an already-running stream before the next independently decodable picture. That supports a startup-boundary concern but does not account precisely for the 2.193-second difference in 263230101.

The four manifests do not record socket join, first independently decodable packet, last packet received at Stop or end-of-input draining time. Existing session delivery summaries cannot reconstruct those recorder boundaries. They showed no multi-second preview/payload outage for the anomalous short manual case. The exact start-versus-stop contribution remains unresolved.

An eight-second healthy late-join loopback control saved approximately 8.32/8.38 seconds with five-second/half-second probe budgets. Smaller probing produced progress earlier (1.27 versus 5.80 seconds), but both retained about the full interval in this control. The five-second probe budget alone did not reproduce the missing 2.193 seconds. Do not change it merely on that assumption.

The older October 1 Pergola 128.381/150-second example remains historical evidence only: its media/logs are outside current retention, and that old manifest lacked the needed capture boundaries. Later 150-second cutoff controls in the project notes passed. No claim that the historical case's exact root cause is now proven.

## Recommended next offline work

1. Add bounded stall handling that distinguishes temporary starvation, true EOF, user Stop, safety cutoff and decoder failure. Preserve the valid received footage and mark any interruption explicitly. Make input cancellation independent of a long blocking FFmpeg read; do not weaken the recording safety limit or repeatedly reconnect a camera automatically.
2. Record socket-join, first decodable video, first/last media PTS, last payload, Stop request and process-end timings. Persist the wall/media difference and gap information with the recording. Test header/keyframe readiness without disguising earlier frames as capture after Start.
3. Replay pauses below/around/above the timeout, true EOF, slow subscribers, Stop/Close during a pause and safety cutoff. Require prompt cancellation, bounded resources, no duplicate/reordered saved packets, preserved originals, and clear gap/stop reasons. Retain the clean doorbell control. Do not manufacture missing video with duplicate frames and call it continuous capture.

This investigation supports an offline recording-stall/cancellation fix next. It does not justify camera/power changes, new hardware purchases, a Cloud-independent direct-capture claim, or changes to typing/identity behavior. Determining the upstream hardware/network/Blink cause requires telemetry not present in these retained files.

## Preservation, scope and evidence

Exported 21 existing files into a private archive, verified their hashes locally and rechecked every original hash after analysis. Catalog access was read-only. No production identity/review/job writes, requeue, camera settings, new camera sessions, Cloud requests, source installation or service restarts were performed. All 169 deployed source hashes and helper/policy hashes match the baseline; DVR/identity/standby PIDs and restart counts are unchanged. Three PC slots remain the same running processes. Pi standby is idle with no model process. Automatic zoom, shadow adjustment and the35931 recovery fallback remain OFF. All private replay processes and sockets exited.

Workspace: `C:/Users/DanSu/Documents/Codex/2026-11-03/good-morning-sage-can-x20/work/delivery-timing-20261130`.
Pi private evidence: `/home/dan/BlinkDVR/.deployment-checks/delivery-timing-20261130`.
Key evidence: `evidence/{media-timestamps,arrival-timing,transport-and-freeze,summary,recording-logs,recorder-replay,recorder-stall-replay,pi-recorder-stall-replay,pi-postflight,pc-postflight}.json`; copied-footage `manifest.json`; reproducible `analyze.py`, `continuity.py`, `replay-recorder.py` and `replay-stall.py`.

The first continuity-check attempt assumed a whole number of TS packets and stopped at the Back Door trailing partial packet. The corrected parser reports that tail and checks only complete packets; original bytes remain intact. The first Windows loopback run emitted expected client-reset messages on receiver close; those callbacks were corrected for later tests. Neither was a live product failure. No dependencies were installed. No deployable fix or packaged application gate is claimed.
