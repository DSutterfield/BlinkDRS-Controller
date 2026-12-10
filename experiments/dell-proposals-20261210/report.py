from pathlib import Path
import json
P=Path(__file__).resolve().parent;a=json.loads((P/'analysis.json').read_text());assert a['completed']and a['quality_exact_all_cases']and a['recommended_proposal_threads']==2
lines=['BlinkDRS focused Dell proposal profile - December10,2026','',
'Private qualification: recommend two Dell ORT proposal threads per worker.',
'Three workers retained; Torch/OpenCV remain1, cache8MiB. Pi stays one model',
'thread; no live catalog/claims/publication were used by the private test.',
'Same three frozen original clips, full models/frames/routes/precision and',
'thresholds, motion zones, native reference/clip guards and warm Type caches.',
'Actual ORT session intra-op1then2 and inter-op1 checked at model readiness.',
'Main model startup excluded. All three full encoded packets matched exactly,',
'including route evidence. Independent one-thread baselines also matched the',
'earlier cache-comparison packet hashes, confirming repeatability.',
'',
'Catalog / camera: one-thread seconds -> two-thread seconds (time saved)']
names={42820:'Water Bowl',42791:'Catio',42795:'Picnic Table'}
for c in a['cases']:lines.append(f"  {c['catalog_id']} / {names[c['catalog_id']]}: {c['one_seconds']:.3f} -> {c['two_seconds']:.3f} ({c['improvement_percent']:.2f}%, {c['one_seconds']-c['two_seconds']:.2f}s).")
lines+=[f"Combined clip-compute latency reduced{a['sum_latency_improvement_percent']:.2f}%.",'',
'The broad profile hid proposal inference inside analyze_video. These focused',
'timers include actual proposal forward/detect, route collection, oriented',
'search and bridge stages. Water Bowl proposal forward made339calls and',
'consumed197.71s out of412.09s at one thread. This identifies a substantial',
'compute cost; references(~2s)and typical transfer(~0.55s)were minor.',
'Do not sum nested inclusive stage times. Exclusive wall fields and the full',
'analyze span are preserved in analysis.json.',
'',
f"Dell available memory minimum{a['dell_available_min_gib']:.2f}GiB even with the three live models resident but idle.",
f"Failed controller probes{a['controller_failed_probes']}.",
'Controller probe p95/max milliseconds across the private run:']
for ep,v in a['controller_api_ms'].items():lines.append(f"  {ep}: {v['p95']:.1f}/{v['maximum']:.1f}.")
lines+=['Client checks during two-thread compute, p95/max milliseconds:']
for ep,v in a['client_ms']['2'].items():lines.append(f"  {ep}: {v.get('p95',0):.1f}/{v.get('maximum',0):.1f}; errors{v['errors']}.")
lines+=['There was no captured one-thread client baseline; these are absolute',
'responsiveness checks. Recorded Clips UI and interactive RDP were not',
'directly tested by this observer. Windows private workers used below-normal',
'priority. All native memory, controller/Live View and start-lease guards stayed',
'enabled; completed original live work was drained and accepted before tests.',
'A coordinator check initially used the wrong frame-cache property name and',
'stopped before creating its pause. It was corrected without a profiler',
'relaunch or interruption of live analysis. Independent guard/expiry ownership',
'and exact saved source are retained with this report.',
'',
'Production rollout is separate. The old monitor1.1.2 boot guard allows only',
'one proposal thread. A compatible wrapper/monitor budget update must keep',
'every generated Pi RPC at one proposal thread, pass policy/protocol/review',
'fence checks, and be installed through a full owned drain, backups and an',
'administrator monitor restart. Verify LOCAL SERVICE/session0 and all three',
'actual models before resuming claims, then measure live acceptance and Pi',
'memory/latency. Do not silently edit proposal_ai_threads under the old boot',
'guard or while old model processes remain loaded.',
'',
'This private test does not establish complete end-to-end latency or guarantee',
'every clip under ten minutes. Claim preparation, transfers, validation queues',
'and authoritative Pi replay/scoring remain additional costs. One ordered',
'pair per clip is not a randomized repeated statistical trial.',
'Private clips, catalogs, galleries, manifests, packet bytes and credentials',
'are excluded from Git. Input/output fingerprints and sanitized timings remain.','']
(P/'RESULTS.txt').write_text('\n'.join(lines),encoding='utf-8');print('\n'.join(lines[:18]))
