from pathlib import Path
import json,statistics
P=Path('work/pi-compact-references-20261210');v=[json.loads(l)for l in(P/'private/rpc-events-final.jsonl').read_text().splitlines()];claims={x['token']:x for x in v if x.get('action')=='claim'and x.get('catalog_id')and x.get('server_ok')};cfg=json.loads((P/'live-config.json').read_text());windows=[('baseline',1796938000,1796940700),('pilot',cfg['start_utc'],cfg['end_utc'])];out={}
for label,lo,hi in windows:
 rows=[]
 for e in v:
  c=claims.get(e.get('token'))
  if not c or e.get('action')!='commit'or e.get('server_status')!='accepted'or not lo<=e['utc']<hi:continue
  rows.append(dict(catalog_id=c['catalog_id'],full=e['utc']-c['started_utc'],claim_service=c['pi_service_seconds'],dell_transfer=e['started_utc']-c['utc'],pi_gate=e['gate_wait_seconds'],pi_service=e['pi_service_seconds']))
 carry=sum(1 for e in v if e.get('action')=='commit'and e.get('server_status')=='accepted'and lo<=e['utc']<hi and claims.get(e.get('token'),{}).get('started_utc',lo)>=0 and claims.get(e.get('token'),{}).get('started_utc',lo)<lo)
 out[label]={'count':len(rows),'carry_in_count':carry,'median':{k:statistics.median(r[k]for r in rows)for k in rows[0]if k!='catalog_id'},'mean':{k:statistics.mean(r[k]for r in rows)for k in rows[0]if k!='catalog_id'},'rows':rows}
(P/'mix-comparison.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:{n:w[n]for n in('count','median','mean')}for k,w in out.items()},indent=2))
