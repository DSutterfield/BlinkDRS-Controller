"""Preserve authenticated receipts on archive SSD; gateway update1.0.1."""
from pathlib import Path
import os,sys,pwd,json,subprocess,shutil,hashlib,signal,time
assert os.geteuid()==0
P=Path(__file__).resolve().parent;ROOT=Path('/var/lib/blinkdrs-verifier');CODE=Path('/opt/blinkdrs-verifier-v1');role=pwd.getpwnam('blink-verifier');dan=pwd.getpwnam('dan')
source=ROOT/'results';dest=Path('/home/dan/BlinkDVR/.verifier-receipt-store-v1');assert not dest.exists()and not os.path.ismount(source)
jobs=json.loads((P/'issued-jobs-private.json').read_text());expected={j['job_id']+'.json'for j in jobs};assert {p.name for p in source.iterdir()}==expected
for j in jobs:assert json.loads((ROOT/'state'/(j['job_id']+'.json')).read_text())['state']=='result'
backup=ROOT/'backups/archive-receipts-20261210';backup.mkdir(parents=True,mode=0o700,exist_ok=False)
for n in('gateway_entry.py','verifier_gateway.py','verifier_wire.py'):shutil.copyfile(CODE/n,backup/n)
shutil.copyfile(ROOT/'gateway.json',backup/'gateway.json')
dest.mkdir(mode=0o2750);os.chown(dest,role.pw_uid,dan.pw_gid);os.chmod(dest,0o2750)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
digests={p.name:sha(p)for p in source.iterdir()}
for p in source.iterdir():
 q=dest/p.name;shutil.copyfile(p,q);os.chown(q,role.pw_uid,dan.pw_gid);os.chmod(q,0o640);assert sha(q)==digests[p.name]
# Stop only this role's forced-command Python connection; automatic retry follows.
for proc in Path('/proc').glob('[0-9]*'):
 try:
  argv=(proc/'cmdline').read_bytes().split(b'\0')
  if proc.stat().st_uid==role.pw_uid and str(CODE/'gateway_entry.py').encode()in argv:os.kill(int(proc.name),signal.SIGTERM)
 except(ProcessLookupError,FileNotFoundError,PermissionError):pass
unit=subprocess.check_output(['systemd-escape','--path','--suffix=mount',str(source)],text=True).strip()
unitfile=Path('/etc/systemd/system')/unit;assert not unitfile.exists()
unitfile.write_text('[Unit]\nDescription=BlinkDRS authenticated verifier archive receipts\nRequiresMountsFor=/home/dan/BlinkDVR\n[Mount]\nWhat='+str(dest)+'\nWhere='+str(source)+'\nType=none\nOptions=bind\n[Install]\nWantedBy=multi-user.target\n')
# Underlying originals remain intact. Unmounted fallback cannot accept writes.
os.chown(source,0,0);os.chmod(source,0)
subprocess.run(['systemctl','daemon-reload'],check=True);subprocess.run(['systemctl','enable','--now',unit],check=True);assert os.path.ismount(source)
pins=json.loads((P/'pi-code-hashes.json').read_text())
for n,h in pins.items():
 assert sha(P/n)==h;tmp=CODE/(n+'.archive-update');shutil.copyfile(P/n,tmp);os.chmod(tmp,0o644);os.replace(tmp,CODE/n)
cfg=json.loads((ROOT/'gateway.json').read_text());cfg.update(version='1.0.1',code_sha256=pins,archive_receipts=True);tmp=ROOT/'gateway.json.archive-update';tmp.write_text(json.dumps(cfg,indent=2));os.chmod(tmp,0o644);os.replace(tmp,ROOT/'gateway.json')
assert all(sha(source/n)==h for n,h in digests.items())
installed=json.loads((ROOT/'install-receipt.json').read_text());installed.update(version='1.0.1',archive_receipt_store=str(dest),receipt_mount_unit=unit);(ROOT/'install-receipt.json').write_text(json.dumps(installed,indent=2))
receipt=dict(passed=True,version='1.0.1',original_receipt_hashes_preserved=True,receipt_count=len(digests),archive_results_mounted=True,underlying_originals_retained=True,only_verifier_connection_restarted=True,controller_restarted=False,analyzers_restarted=False)
(P/'archive-receipts-proof.json').write_text(json.dumps(receipt,indent=2));os.chmod(P/'archive-receipts-proof.json',0o644);print(json.dumps(receipt))
