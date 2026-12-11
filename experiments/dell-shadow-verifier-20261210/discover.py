from pathlib import Path
import json,time,collections
P=Path('work/dell-shadow-verifier-20261210');D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');rows=[]
for slot in range(1,4):
 dirs=sorted([p for p in(D/'data'/('slot-'+str(slot))).iterdir()if p.is_dir()and len(p.name)==32],key=lambda p:p.stat().st_mtime,reverse=True)[:70]
 for p in dirs:
  if not all((p/n).is_file()for n in('manifest.json','pending-result.json','receipt.json')):continue
  m=json.loads((p/'manifest.json').read_text());r=json.loads((p/'receipt.json').read_text())
  if r.get('status')!='accepted':continue
  packet=json.loads((p/'pending-result.json').read_text());proof=packet.get('route_evidence')or{};data=proof.get('data')or{};obs=packet['observations']
  rows.append(dict(catalog_id=m['catalog_id'],path=str(p),slot=slot,duration=data.get('count',0)/data.get('fps',1),types=dict(collections.Counter(o['subject_type']for o in obs)),observations=len(obs),detail_rows=len(proof.get('details',[])),route_native=len(proof.get('native',[])),mtime=(p/'receipt.json').stat().st_mtime))
(P/'available-private.json').write_text(json.dumps(rows,indent=2));print('retained accepted candidates',len(rows));print(json.dumps([{k:v for k,v in r.items()if k!='path'}for r in sorted(rows,key=lambda r:r['catalog_id'])[-35:]],indent=2))
