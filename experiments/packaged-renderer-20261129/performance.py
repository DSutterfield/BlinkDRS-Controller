from pathlib import Path
import json
P=Path(__file__).resolve().parent;r=json.loads((P/'evidence/load-results.json').read_text());out=[];numbers={40019:'263320183',39291:'263300005',39336:'263300050'}
for run in r:
 stages=[]
 for a in run['accepted']:
  t=run['timeline'][a['token']];stages.append(dict(clip_number=numbers[a['catalog_id']],helper_seconds=a['seconds'],input_download_seconds=t['references.sqlite']['mtime']-t['manifest.json']['mtime'],analysis_seconds=t['pending-result.json']['mtime']-t['references.sqlite']['mtime'],submit_validate_seconds=t['receipt.json']['mtime']-t['pending-result.json']['mtime']))
 out.append(dict(role=run['role'],seconds=run['seconds'],total_pc_cpu_seconds=run['total_pc_cpu_seconds'],stages=stages))
if len(out)==2:
 b,c=out;result=dict(passed=all(x['passed']for x in r),runs=out,elapsed_reduction_percent=100*(1-c['seconds']/b['seconds']),pc_cpu_reduction_percent=100*(1-c['total_pc_cpu_seconds']/b['total_pc_cpu_seconds']),single_pair=True,pi_cpu_not_in_pc_job_accounting=True);(P/'evidence/performance.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
else:print(json.dumps(out))
