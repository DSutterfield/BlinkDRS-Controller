"""Offline slow-clip timing report 1.0.0, 2026-12-09.

Reads preserved catalog cutoff, Dell RPC events and worker logs; never contacts
production or changes jobs. Accepted timestamps define the reporting window.
"""
import argparse,collections,datetime,json,math,re,statistics
from pathlib import Path
VERSION='1.0.0'
UPDATED='2026-12-09'
def stats(values):
 x=sorted(values)
 return {'n':len(x),'median':statistics.median(x)if x else None,'p95':x[max(0,math.ceil(.95*len(x))-1)]if x else None,'max':max(x)if x else None}
def analyze(snapshot,rpc,logs,start,end):
 accepted=[r for r in snapshot['accepted']if start<=r['accepted_at']<end and r['owner'].startswith('DRS01_SVR-slot-')]
 events=collections.defaultdict(list)
 for r in rpc:
  if r.get('action')=='commit'and r.get('server_status')=='accepted':events[r.get('token')].append(r)
 worker=collections.defaultdict(list)
 for slot,text in logs:
  for line in text.splitlines():
   m=re.search(r'Accepted clip (\d+) in ([\d.]+)s, duplicate=(True|False)',line)
   if m:
    # Current Dell logs are local CST for this historical audit. Require an
    # explicit matching window; do not claim summer/DST support from this path.
    try:t=datetime.datetime.strptime(line[:23],'%Y-%m-%d %H:%M:%S,%f').replace(tzinfo=datetime.timezone(datetime.timedelta(hours=-6))).timestamp()
    except ValueError:continue
    worker[int(m[1]),slot].append((t,float(m[2]),m[3]=='True'))
 rows=[]
 for a in accepted:
  row={'catalog_id':a['catalog_id'],'accepted_at':a['accepted_at']};slot=int(a['owner'].rsplit('-',1)[-1]);matches=worker[a['catalog_id'],slot]
  log=min(matches,key=lambda r:abs(r[0]-a['accepted_at']))if matches else None
  if log and abs(log[0]-a['accepted_at'])<=120:row.update(total_seconds=log[1],receipt_duplicate=log[2])
  ev=sorted(events[a['token']],key=lambda r:r['utc'])
  if ev:
   e=ev[0];row.update(commit_rpc_seconds=e.get('total_seconds'),gate_wait_seconds=e.get('gate_wait_seconds'),pi_service_seconds=e.get('pi_service_seconds'))
   if row.get('total_seconds')is not None and e.get('total_seconds')is not None:
    residual=row['total_seconds']-e['total_seconds']
    if residual>=-1:row['before_commit_seconds']=max(0,residual)
  rows.append(row)
 timed=[r for r in rows if'total_seconds'in r]
 def group(z):return {'n':len(z),**{k:stats([r[k]for r in z if r.get(k)is not None])for k in ['total_seconds','before_commit_seconds','gate_wait_seconds','pi_service_seconds']}}
 return {'component':'slow_clip_timing_report','version':VERSION,'date_updated':UPDATED,'window_utc':[start,end],'accepted_attempts':len(rows),'unique_accepted_clips':len({r['catalog_id']for r in rows}),'worker_timing_coverage':len(timed),'rpc_timing_coverage':sum('commit_rpc_seconds'in r for r in rows),'missing_worker_timing':[r['catalog_id']for r in rows if'total_seconds'not in r],'all':group(timed),'over_10_minutes':group([r for r in timed if r['total_seconds']>600]),'over_12_minutes':group([r for r in timed if r['total_seconds']>720]),'rows':sorted(rows,key=lambda r:-r.get('total_seconds',-1)),'timing_note':'Before-commit includes input downloads, inference, route/detail preparation and serialization; cannot be labeled neural inference alone. Group medians are separate distributions and do not add. Timings exclude the initial claim RPC. Counts are observed timings; missing coverage is explicit. Worker timestamps use CST (UTC-6) for this winter audit.'}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--snapshot',required=True,type=Path);p.add_argument('--rpc',required=True,type=Path);p.add_argument('--worker-directory',required=True,type=Path);p.add_argument('--start',required=True,type=float);p.add_argument('--end',required=True,type=float);p.add_argument('--output',required=True,type=Path);args=p.parse_args()
 if args.end<=args.start:p.error('end must follow start')
 rpc=[]
 for line in args.rpc.read_text(encoding='utf-8').splitlines():
  if line.strip():rpc.append(json.loads(line))
 logs=[(int(f.stem.split('-')[1]),f.read_text(encoding='utf-8',errors='replace'))for f in args.worker_directory.glob('slot-*.log')]
 result=analyze(json.loads(args.snapshot.read_text(encoding='utf-8')),rpc,logs,args.start,args.end);args.output.write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in result.items()if k not in ['rows','all','over_10_minutes','over_12_minutes']}));print('Over 10 minutes:',result['over_10_minutes']['n'],'Over 12 minutes:',result['over_12_minutes']['n'])
if __name__=='__main__':main()
