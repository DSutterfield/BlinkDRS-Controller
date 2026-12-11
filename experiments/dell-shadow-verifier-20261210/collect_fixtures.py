from pathlib import Path
import subprocess,json,time,hashlib,shutil
P=Path(__file__).resolve().parent;REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';RP='/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210/';meta={r['catalog_id']:r for r in json.loads((P/'available-private.json').read_text())};done=set();start=time.time()
(P/'fixture-status-json.sh').write_text("set -eu\npython3 - <<'PY'\nfrom pathlib import Path\nimport json\nP=Path('"+RP+"')\nprint(json.dumps(dict(cases=json.loads((P/'fixture-progress.json').read_text())['cases']if(P/'fixture-progress.json').exists()else[],ready=(P/'fixtures-ready.json').exists())))\nPY\n",newline='\n')
def remote():return json.loads(subprocess.check_output(['dotnet',REMOTE,str(P/'fixture-status-json.sh')],text=True,timeout=30))
def download(n):
 dest=P/n;dest.parent.mkdir(parents=True,exist_ok=True);subprocess.run(['dotnet',REMOTE,'download',RP+n,str(dest)],check=True)
while time.time()-start<1200:
 v=remote()
 for row in v['cases']:
  cid=row['catalog_id']
  if cid in done:continue
  root=P/'fixture'/str(cid);root.mkdir(exist_ok=True)
  for n in('manifest.json','pending-result.json','receipt.json'):shutil.copyfile(Path(meta[cid]['path'])/n,root/n)
  for n in('video.mp4','references.sqlite'):download('fixture/'+str(cid)+'/'+n)
  done.add(cid);(P/'collection-progress.json').write_text(json.dumps(dict(cases=sorted(done),utc=time.time())));print('Collected private case '+str(cid),flush=True)
 if v['ready']:break
 time.sleep(5)
else:raise TimeoutError('Private fixture collection deadline')
for n in('cases.json','fixtures-ready.json','fixture-hashes.json','snapshot-result.json'):download(n)
def sha(path):
 h=hashlib.sha256()
 with path.open('rb')as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
pins=json.loads((P/'fixture-hashes.json').read_text())
for n,h in pins.items():assert sha(P/'fixture'/n)==h,'Private transfer hash mismatch:'+n
(P/'collected-ready.json').write_text(json.dumps(dict(passed=True,cases=len(done),files=len(pins),utc=time.time()),indent=2));print('All12private fixtures and frozen gallery hash-verified',flush=True)
