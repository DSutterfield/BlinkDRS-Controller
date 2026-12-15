"""Append observed post-run resources and unchanged-production evidence to the timing report."""
from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller')
a=json.loads((P/'analysis.json').read_text());status=json.loads((D/'data/status.json').read_text());assert all(v['alive']for v in status['slots'].values())
digest=hashlib.sha256((D/'config.json').read_bytes()).hexdigest();assert digest=='74a77f0c2b91b45ca7d7950e24ea811daf7a34e1e6462beb8464c77950afecb0'
old=json.loads((R/'experiments/dell-proposal-contention-20261214/analysis.json').read_text())['dell_restored']['original_slots_alive']
a['dell_restored']=dict(slots_alive=status['slots'],same_pids_as_previous_session=status['slots']==old,config_sha256=digest)
rows=[json.loads(line)for line in(P/'pi-resources.jsonl').read_text().splitlines()]
a['pi_resources']=dict(samples=len(rows),minimum_available_gib=min(r['available_kib']for r in rows)/1024**2,maximum_temperature_c=max(r['temperature_c']for r in rows))
a['native_decoder_preflight']=json.loads(Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Free-Decoders-20261215\decoder-preflight.json').read_text())
a['native_affinity_preflight']=json.loads(Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Free-Decoders-20261215\affinity-preflight.json').read_text())
t=a['sum_compute_seconds'];a['pinned_slowdown_vs_unrestricted_torch2_percent']=100*(t['candidate']/t['torch2-control']-1)
(P/'analysis.json').write_text(json.dumps(a,indent=2),encoding='utf-8')
print(json.dumps({k:a[k]for k in('pi_resources','dell_restored','pinned_slowdown_vs_unrestricted_torch2_percent')}))
