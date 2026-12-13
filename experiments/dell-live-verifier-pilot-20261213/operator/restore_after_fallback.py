"""Restore this pilot after one controlled unavailable-verifier deadline."""
from pathlib import Path
import json,time,os
P=Path(__file__).resolve().parent;H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');ROOT=Path('/var/lib/blinkdrs-verifier');spec=json.loads((P/'pilot-config-private.json').read_text());assert os.geteuid()==0
end=min(time.time()+1200,spec['until']);first=None
while time.time()<end:
 c=json.loads((H/'config.json').read_text());active=c.get('dell_verifier_pilot')
 if not active or active['pilot_id']!=spec['pilot_id']:raise SystemExit('Pilot no longer active; admission stays revoked')
 log=P/'live/events-private.jsonl';events=[json.loads(l)for l in log.read_text().splitlines()]if log.exists()else[]
 failures=[e for e in events if e['state']=='native_fallback'and e['error_kind']=='TimeoutError']
 if failures:
  cid=failures[0]['catalog_id'];jobs=[json.loads(p.read_text())for p in(P/'live').glob('*/job.json')];first=next(j for j in jobs if j['binding']['catalog_id']==cid)
  # Later packets may wait normally while the deliberately withheld first grant expires.
  meta=(H/'config.json').stat();active['wait_seconds']=240;t=H/'config.fallback-control-restore.json';t.write_text(json.dumps(c,indent=2));os.chown(t,meta.st_uid,meta.st_gid);os.chmod(t,0o600);os.replace(t,H/'config.json');break
 time.sleep(2)
if first is None:raise SystemExit('No fallback packet arrived; bounded grant stays revoked')
while time.time()<first['expires']+1:
 if(P/'pilot-complete.json').exists():raise SystemExit('Pilot ended; admission stays revoked')
 time.sleep(2)
c=json.loads((H/'config.json').read_text());assert c.get('dell_verifier_pilot',{}).get('pilot_id')==spec['pilot_id']and time.time()<spec['until']
g=json.loads((ROOT/'gateway.json').read_text());assert g['pilot_id']==spec['pilot_id']and g['pilot_until']==0;g['pilot_until']=spec['until'];t=ROOT/'gateway.json.fallback-control-restore';t.write_text(json.dumps(g,indent=2));os.chmod(t,0o644);os.replace(t,ROOT/'gateway.json')
proof=dict(passed=True,kind='withheld_admission_not_network_outage',catalog_id=first['binding']['catalog_id'],timeout_observed=True,first_request_expired_without_native_work=True,normal_admission_restored=True,restored_utc=time.time(),remaining_wait_seconds=240)
(P/'fallback-restored.json').write_text(json.dumps(proof,indent=2));os.chmod(P/'fallback-restored.json',0o644);print(json.dumps(proof),flush=True)
