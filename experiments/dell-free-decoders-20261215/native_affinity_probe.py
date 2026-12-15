"""Native preflight: constrain only short-lived owned child processes; verify inheritance."""
from pathlib import Path
import os,sys,json,subprocess
from cpu_pairs import topology,plan,set_self,masks

def child(mask):
 before=masks();actual=set_self(mask)
 probe=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--query-only'],capture_output=True,text=True,timeout=20,creationflags=0x08004000)
 if probe.returncode:raise RuntimeError(probe.stderr)
 inherited=json.loads(probe.stdout)
 if inherited['process_mask']!=mask or masks()['process_mask']!=mask:raise ValueError('Affinity inheritance/check failed')
 return dict(requested_mask=mask,before=before,actual=actual,inherited_child=inherited)

def run(local=False):
 before=masks();info=topology()
 if local:
  representatives=[r['mask']&-r['mask']for r in info['cores']if r['group']==0 and r['mask']&before['process_mask']]
  if len(representatives)<2:raise ValueError('Need two permitted physical cores for local API selftest')
  targets=[representatives[0]|representatives[1]];layout=None
 else:
  if os.environ.get('COMPUTERNAME','').upper()!='DRS01_SVR':raise ValueError('Run production-layout preflight only on Dell')
  layout=plan(info);targets=layout['pairs']
 rows=[]
 for mask in targets:
  result=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--child',str(mask)],capture_output=True,text=True,timeout=35,creationflags=0x08004000)
  if result.returncode:raise RuntimeError(result.stderr)
  rows.append(json.loads(result.stdout))
 if masks()!=before:raise ValueError('Preflight changed parent affinity')
 out=dict(passed=True,topology=info,layout=layout,rows=rows,parent_unchanged=True,only_owned_short_lived_processes_modified=True)
 if not local:(Path(__file__).resolve().parent/'affinity-preflight.json').write_text(json.dumps(out,indent=2))
 return out
if __name__=='__main__':
 if sys.argv[1:2]==['--query-only']:value=masks()
 elif sys.argv[1:2]==['--child']:value=child(int(sys.argv[2]))
 else:value=run(local=sys.argv[1:]==['--local-selftest'])
 print(json.dumps(value))
