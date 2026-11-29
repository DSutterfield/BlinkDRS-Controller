from pathlib import Path
import json
P=Path(__file__).resolve().parent;E=P/'evidence';Q=P/'pi-results/evidence';perf=json.loads((E/'performance.json').read_text());quality=json.loads((Q/'quality.json').read_text());regs=json.loads((E/'regressions.json').read_text());start=json.loads((E/'startup.json').read_text());published=json.loads((Q/'published-load-validation.json').read_text())
assert len(json.loads((E/'packet-parity.json').read_text()))==6 and regs['passed'] and regs['tests']==164 and published['passed'];assert json.loads((E/'load-complete.json').read_text())['passed'];assert json.loads((Q/'packaged-confirmations.json').read_text())['animal_confirmations']==14
b,c=perf['runs'];table='\n'.join('| '+r['clip_number']+' | '+str(r['animal_crops'])+' | '+str(r['animal_cards'])+' |'for r in quality['clips'])
text=f'''# Packaged Windows/Pi load check — November 29, 2026

PASS for the tested controls. Candidate **C1.2.128 / H1.0.56**, copied installed **W1.1.77**. Remains offline and uncommitted. Live C1.2.125/H1.0.53/W1.1.77, three PC slots and Pi standby unchanged. Automatic zoom, shadow adjustment and the 35931 recovery fallback remain OFF.

## Speed and CPU

| Three simultaneous copied jobs | End-to-end seconds | Total private PC CPU-seconds |
|---|---:|---:|
| Baseline C127/H55 | {b['seconds']:.3f} | {b['total_pc_cpu_seconds']:.3f} |
| Candidate C128/H56 | {c['seconds']:.3f} | {c['total_pc_cpu_seconds']:.3f} |

This pair used **{perf['elapsed_reduction_percent']:.2f}% less elapsed time and {perf['pc_cpu_reduction_percent']:.2f}% less PC CPU**. Batch elapsed 16m47s versus 12m21s. Startup excluded. CPU uses Windows Job accounting for all private workers, models, renderers and transport descendants; excludes live work and Pi CPU. End-to-end time includes claim polling, input transfer, inference, submission, native Pi validation and accepted receipts. All six jobs accepted once, no released/failed/retry attempt. Frozen originals, reference/variant galleries, model assets, zones, thread settings and excluded flags. Real recording, human reviews and the three live helpers continued.

This is one paired load run, not a sustained throughput estimate. The prior four source-only full-analysis rounds showed consistent CPU reduction (~14%) but variable elapsed results (one candidate slightly slower). Do not promise a 26% sustained backlog improvement from this pair.

Per-clip full helper round trips: 263320183 955.8→708.5s; 263300005 536.3→434.4s; 263300050 904.4→675.4s. Pi submission/validation remained material: candidate 140.6 / 67.4 / 147.2s respectively. No reduced validation or tamper checks. Pi keeps its exact original renderer fallback because its pinned binary lacks the select filter.

## Actual package, transport and reviews

162 source pins match repository, package ZIP and test copy. 18 copied Windows package files match installed bytes. The normal unmodified H56 supervisor started all three models Ready in {start['seconds']:.2f}s with private claims initially paused. Pi standby source/model/renderer verification passed; no fallback model started or live policy edited. Copied About shows Windows 1.1.77 dated 2026-11-23 and controller 1.2.128 dated 2026-11-29.

The six fresh baseline/candidate jobs used actual unmodified helper slot(), pinned SSH transport and Coordinator claim/export/commit through separate full-gallery private queues. Every complete packet is identical to previously validated final inference after removing only token and manifest SHA. No crop geometry/pixel, Type, vector, confidence or route evidence differences. Published database Type, JPEG and membership results match baseline/candidate. Further candidate catalog copies pass seven actual assignments for 24 animal crops across these three fresh analyses, with zero cross-animal row/JPEG changes and zero rescoring after acceptance.

The copied Windows app completed uninterrupted 15-second playback of 263320183 and 263300050. Three actual Windows Confirm/Change clicks finished the two Dogs and Cat in 263320183 (15 animal crops), leaving Person entries pending. The remaining eleven animal confirmations used the same native review API on the older and Cat controls. Reopening 263300050 showed separate reviewed Cat cards Jiminy (3 crops), Kushka (2), Lola (1), stable labels and correct Cat typing. Completing playback never cleared pending review. Completing every identity, or explicit Review Clip for remaining Person entries, cleared the clip flag. List order stayed stable.

| Copied control | Animal crops | Confirmations |
|---|---:|---:|
{table}

**40 animal crops → 14 confirmations; 26 saved (65%).** One action finishes each physical animal's path, without mixing Dog/Cat/Person or separate animals, extra background cards in these controls, or rescoring an accepted path. Lola is a legitimate singleton. This tests path completion and Type; it does not assert every automatic individual-name suggestion is correct. Older crossings use previously validated recorded detections; only the three main controls were freshly inferred in this load run.

All 164 relevant route, Type, uncertain-evidence, source/ownership/tamper, renderer/fallback and review regressions passed against the exact source. Historical tests lacking external media are not represented as passing.

## Responsiveness and live safety

Baseline and candidate each completed 24 private health/sync polls. Candidate inference worst combined poll {json.loads((Q/'candidate-polling.json').read_text())['max_seconds']:.3f}s; additional 24 polls during concurrent Pi validation worst {json.loads((Q/'validation-polling.json').read_text())['max_seconds']:.3f}s. Two 15-second copied playbacks reached Finished; this is not a frame-by-frame dropped-frame measurement.

Natural Back Door and Catio recordings imported during the test. Postflight live Cloud reachable; DVR821596, identity821631 and standby821867 active, NRestarts0. Live supervisor12480 and slots12648/11468/1204 unchanged, PC/Pi configs and 162 live source pins verified. Production review app5864 untouched. All private helper configs disabled; owned helper processes, copied app and test tunnel exited. All four private API attempts have MainPID0. No live job claimed by test, live requeue, deployment, restart, commit or settings change.

## Fixture diagnostics retained

Initial compact UI fixtures lacked their sync singleton and regenerated public numbers; repaired privately before review checks. A private API restart needed a fresh port after TIME_WAIT. HTTP harness final assertion compared 14 total actions with 11 remaining actions; all 14 independently validated without repeating confirmations. The candidate polling script initially reused the baseline filename; both runs passed, but the first timing distribution was overwritten and is not claimed. Candidate timings and a separate validation polling set are preserved. Cleanup first rejected a shell-wrapper MainPID; verified its exact private API command and stopped only that test unit. These were harness repairs, not product source changes.

Next: verify final deployment bundle and fresh rollback backup before a controlled deployment if authorized. Keep original Pi renderer fallback and all three excluded features off. No extra live slot or Pi analysis activation was tested or enabled.
'''
(P/'RESULTS.md').write_text(text,encoding='utf-8')
(E/'completion.json').write_text(json.dumps(dict(passed=True,source_pins=162,regressions=164,animal_crops=40,confirmations=14,saved_confirmations=26,pc_cpu_reduction_percent=perf['pc_cpu_reduction_percent'],elapsed_reduction_percent=perf['elapsed_reduction_percent'],single_load_pair=True,not_deployed=True,live_slots_unchanged=3,excluded_features_off=True,private_processes_stopped=True),indent=2))
print('Final report and assertions saved')
