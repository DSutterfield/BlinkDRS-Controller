from pathlib import Path
import json
P=Path(__file__).resolve().parent;F=P.parent/'renderer-full-20261129';out=[]
def norm(f):
 d=json.loads(f.read_text());d.pop('token');d.pop('manifest_sha256');return d
for role in ('baseline','candidate'):
 for slot,cid in ((1,40019),(2,39291),(3,39336)):
  files=list((P/('helper-'+role)/f'slot-{slot}').glob('*/pending-result.json'))
  if not files:continue
  assert len(files)==1
  expected=F/'rounds/4-candidate'/str(slot)/f'0-{cid}-packet.json';assert norm(files[0])==norm(expected),(role,cid,'Packet changed')
  out.append(dict(role=role,catalog_id=cid,identical_to_previous_final_inference=True))
(P/'evidence/packet-parity.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
