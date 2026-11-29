from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parent;O=P.parent/'jiminy-cpu-20261129';cases={40019:(1,'263320183'),39291:(2,'263300005'),39336:(3,'263300050')};result=[]
def normalized(f):
 d=json.loads(f.read_text())
 for k in ('token','manifest_sha256'):d.pop(k)
 return d
for cid,(slot,num)in cases.items():
 files=sorted((P/'rounds').glob(f'*/{slot}/0-{cid}-packet.json'))
 if not files:continue
 expected=normalized(O/'rounds/0-candidate'/str(slot)/f'0-{cid}-packet.json')
 for f in files:assert normalized(f)==expected,('Full inference changed',num,f)
 result.append(dict(clip_number=num,matched_packets=len(files),all_equal_to_prior_typing_fixed_reference=True))
(P/'evidence/packet-parity-progress.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
