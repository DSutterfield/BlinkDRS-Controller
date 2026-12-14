from pathlib import Path
import json,time,statistics
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');now=time.time();start=now-3600;rows=[];bad=0
for line in(D/'transport/transport-events.jsonl').read_text().splitlines():
 try:r=json.loads(line)
 except ValueError:bad+=1;continue
 if start<=r.get('utc',0)<=now:rows.append(r)
out=dict(start=start,end=now,historical_malformed_or_incomplete_lines=bad,limitations='Transfer log has no lease tokens or file paths; aggregate command durations cannot be joined exactly to individual clips.',modes={})
for mode in('download','upload'):
 a=[r for r in rows if r.get('mode')==mode];v=sorted(r['seconds']for r in a)
 out['modes'][mode]=dict(count=len(a),median_seconds=statistics.median(v)if v else None,p95_seconds=v[min(len(v)-1,int(.95*len(v)))]if v else None,maximum_seconds=max(v)if v else None,failed_commands=sum(r.get('returncode',0)!=0 for r in a),database_busy_warnings=sum(len(r.get('database_busy_warnings',[]))for r in a))
(P/'passive-transfer.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
