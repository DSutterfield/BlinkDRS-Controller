from pathlib import Path
import json,statistics
P=Path(__file__).resolve().parent;a=json.loads((P/'profile-analysis.json').read_text());assert a['passed']and a['packet_equality_all_cases']
lines=['BlinkDRS Dell pre-Pi profile and cache comparison - December10,2026','',
'Decision: retain8MiB pet-feature cache on Dell and Pi. No64MiB setting was',
'deployed. It produced no extra cache hits on these three full clips, was',
'about1%slower on Dell, and17%slower in the fresh Pi replay comparison.',
'',
'Private Dell test: three workers, Torch/OpenCV/proposal1/1/1; same pinned',
'source, models, original videos, full routes/frames/thresholds, motion zones',
'and frozen native reference/clip guards. Two rounds8then64MiB, fresh models',
'and identical warm Type-cache copies. Main model startup excluded; first',
'detail-model use included. Full encoded packet SHA matched for every pair.',
'No live claims, publication, job resets or human-crop changes.',
'',
'Camera / catalog: cache8 seconds -> cache64 seconds (change; lower is better)']
names={42820:'Water Bowl',42791:'Catio',42795:'Picnic Table'}
for c in a['cases']:lines.append(f"  {names[c['catalog_id']]} / {c['catalog_id']}: {c['cache8_seconds']:.3f} -> {c['cache64_seconds']:.3f} ({-c['improvement_percent']:+.2f}%).")
lines+=['',
'Pet-feature hits/misses were unchanged across sizes:9/75,4/104,62/242.',
'The larger cache retained more inputs but none were subsequently reused.',
'All observed detailed-SSD inputs were distinct; no duplicate-forward saving',
'was demonstrated in that instrumented detector. YOLO proposal calls were',
'not individually timed in this broad run.',
'',
'First baseline Water Bowl: full Dell analyze413.59s, references2.13s,',
'pet-feature method21.52s, detailed SSD forward45.37s/56calls. The broader',
'analyze_video exclusive span283.53s still includes uninstrumented route',
'collection/proposal work; it must not be attributed entirely to a specific',
'detector until the focused profile measures it. Nested inclusive spans',
'overlap; do not add inclusive recover/detail/analyze times together.',
'Recorded overnight transfers were short:220downloads median0.547s, p954.015s,',
'max5.766s;141uploads median0.547s,max2.859s; zero nonzero return codes.',
'Transfer events lack lease tokens, so these are aggregate bounds rather than',
'exact per-clip transfer joins. Two malformed/blank historical rows retained.',
'',
'Pi private full-gallery replay of retained Catio42669, one model thread,',
'CPU100%, memory1536MiB, swap0, existing scoring/frame-cache optimizations:',
f"  cache64: {a['pi_cache64']['replay_seconds']:.3f}s; fresh cache8: {a['pi_cache8']['replay_seconds']:.3f}s.",
f"  older cache8 reference: {a['pi_cache64']['baseline_replay_seconds']:.3f}s.",
'All recovered observations matched exactly; native source/input/reference',
'and publication fences stayed enabled. Both private observers finished',
'without error or stopping production. First64qualification attempt was',
'stopped earlier when the previous failed Dell harness resumed live claims;',
'the completed uniquely named attempt2 and fresh8results are used here.',
'',
f"Dell minimum available memory: {a['dell_minimum_available_gib']:.2f}GiB.",
f"Failed controller probes: {a['controller_failed_probes']}.",
'Controller API p95/max milliseconds during combined private comparisons:']
for ep,v in a['controller_api_ms'].items():lines.append(f"  {ep}: {v['p95']:.1f}/{v['maximum']:.1f}.")
for size,run in((64,'replay64-attempt2'),(8,'replay8-paired')):
 obs=json.loads((P/(run+'-observer.json')).read_text());assert obs['error']is None
 samples=[json.loads(l)for l in(P/(run+'-samples.jsonl')).read_text().splitlines()]
 peak=max(int(r['resources'].get('memory.peak',0))for r in samples)/1048576
 oom=max((int(l.split()[1])for r in samples for l in r['resources'].get('memory.events','').splitlines()if l.startswith('oom_kill ')),default=0)
 lines.append(f'Pi cache{size}: observed kernel peak{peak:.2f}MiB, OOM kills{oom}; private observer errorNone.')
lines+=['',
'Safety/recovery: only new claims paused with an expiring owner-specific',
'marker; existing live work drained and accepted. Three private workers',
'computed while the three live model processes remained idle. Native',
'Windows owned-job cleanup,90second start lease, available-memory and',
'controller/Live View guards protect the test. Completion released only its',
'owned pause; live helpers remained enabled and unchanged.',
'Two earlier private harness failures (stdlib profile-name collision and',
'transient JSON sharing denial) yielded no complete trial. Their evidence',
'was preserved; live claims resumed. The corrected launcher checks native',
'Torch/stdlib imports and five metadata lease/retry tests before any pause.',
'',
'Next focused test is staged separately: same three clips, cache8, three',
'workers, Torch/CV1; proposal threads1versus2 checked in actual ORT sessions.',
'It adds proposal forward and route-collection timing; exact full-packet',
'equality is mandatory. This report does not claim two threads were deployed.',
'Pi remains one thread. Do not inherit a Dell thread/cache experiment on Pi.',
'',
'Limits: one ordered pair per clip, not a randomized statistical study.',
'These are private Dell compute/evidence times; full live turnaround also',
'includes claim preparation, queue waits, transfers and authoritative Pi',
'validation. The under-ten-minute end-to-end goal is not yet guaranteed.',
'Private original clips/catalogs/galleries/manifests/packets/tokens are excluded',
'from Git; sanitized results, source and input/result fingerprints are kept.','']
(P/'RESULTS.txt').write_text('\n'.join(lines),encoding='utf-8');print('\n'.join(lines[:22]))
