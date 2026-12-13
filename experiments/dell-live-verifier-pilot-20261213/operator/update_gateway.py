from pathlib import Path
import os,json,hashlib,shutil,pwd,signal,time
P=Path(__file__).resolve().parent;ROOT=Path('/var/lib/blinkdrs-verifier');CODE=Path('/opt/blinkdrs-verifier-v1')
assert os.geteuid()==0
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
expected=json.loads((P/'gateway-update-hashes.json').read_text());assert all(h(P/n)==v for n,v in expected.items())
cfg=json.loads((ROOT/'gateway.json').read_text());assert cfg['version']=='1.0.1'and cfg['mode']=='qualification'
assert all(h(CODE/n)==v for n,v in cfg['code_sha256'].items())
assert all(os.path.ismount(ROOT/n)for n in ('inputs/blobs','results'))
receipt_hashes={p.name:h(p)for p in(ROOT/'results').glob('*.json')}
backup=ROOT/'backups/live-pilot-gateway-20261213';backup.mkdir(mode=0o700)
for n in expected:shutil.copyfile(CODE/n,backup/n)
shutil.copyfile(ROOT/'gateway.json',backup/'gateway.json')
for n,v in expected.items():
 temp=CODE/(n+'.pilot-update');shutil.copyfile(P/n,temp);os.chmod(temp,0o644);os.replace(temp,CODE/n);assert h(CODE/n)==v
cfg.update(version='1.1.0',date_updated='2026-12-13',mode='pilot-capable',pilot_until=0,pilot_id='')
cfg['code_sha256'].update(expected);temp=ROOT/'gateway.json.pilot-update';temp.write_text(json.dumps(cfg,indent=2));os.chmod(temp,0o644);os.replace(temp,ROOT/'gateway.json')
uid=pwd.getpwnam('blink-verifier').pw_uid
for proc in Path('/proc').glob('[0-9]*'):
 try:
  if proc.stat().st_uid==uid and str(CODE/'gateway_entry.py').encode()in(proc/'cmdline').read_bytes().split(b'\0'):os.kill(int(proc.name),signal.SIGTERM)
 except(FileNotFoundError,ProcessLookupError,PermissionError):pass
assert all(h(ROOT/'results'/n)==v for n,v in receipt_hashes.items())
out=dict(passed=True,version='1.1.0',live_grant_enabled=False,existing_receipts_preserved=len(receipt_hashes),only_verifier_connection_restarted=True)
(P/'gateway-update-proof.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
