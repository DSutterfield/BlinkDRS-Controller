"""Stage protected verifier1.2.0,2026-12-13; public config only, no keys copied."""
from pathlib import Path
import argparse,json,hashlib,shutil
P=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--runtime',required=True);parser.add_argument('--analyzer',required=True);parser.add_argument('--stage',required=True);parser.add_argument('--dell-runtime-path',required=True);parser.add_argument('--dell-analyzer-path',required=True);args=parser.parse_args()
R=Path(args.runtime);D=Path(args.analyzer);S=Path(args.stage)
if S.exists():raise SystemExit('Use a new reviewed staging directory; never replace an active installer')
def sha(f):
 h=hashlib.sha256()
 with Path(f).open('rb')as stream:
  for b in iter(lambda:stream.read(1048576),b''):h.update(b)
 return h.hexdigest()
cfg=json.loads((D/'config.json').read_text());connection=json.loads((D/'transport/connection.json').read_text());assert cfg['max_slots']==3 and cfg['enabled']
expected=connection['fingerprint_sha256'];import base64
known=(D/'transport/known_hosts').read_bytes();fields=next(l for l in known.decode().splitlines()if l and not l.startswith('#')).split();actual='SHA256:'+base64.b64encode(hashlib.sha256(base64.b64decode(fields[2])).digest()).decode().rstrip('=');assert actual==expected
original=json.loads((R/'runtime-manifest.json').read_text())['files'];files={n:h for n,h in original.items()if n.startswith(('python/','lib/','http/','ffmpeg/','vendor/'))};files.update({'source/'+n:h for n,h in cfg['source_sha256'].items()})
assert len(cfg['source_sha256'])==172 and all(sha(R/'source'/n)==h for n,h in cfg['source_sha256'].items())
for n in('ssh.exe','ssh-keygen.exe'):files['ssh/'+n]=sha(D/'transport'/n)
app=['verifier_wire.py','verifier_client.py','verifier_native.py','verifier_service.py','private_job.py','handoff_boundary.py','route-flags.json','runtime-pins.json','known_hosts']
S.mkdir(parents=True)
for n in app:
 if n not in('runtime-pins.json','known_hosts'):shutil.copyfile(P/n,S/n)
(S/'known_hosts').write_bytes(known)
(S/'runtime-pins.json').write_text(json.dumps(dict(source=cfg['source_sha256'],renderer_sha256=sha(R/'ffmpeg/ffmpeg.exe')),indent=2))
install=dict(version='1.2.0',date_updated='2026-12-13',runtime_source=args.dell_runtime_path,analyzer_root=args.dell_analyzer_path,source_pins=cfg['source_sha256'],host=connection['host'],port=connection['port'],host_key_type=connection['host_key_type'],host_fingerprint=expected,app_files=app)
(S/'install.json').write_text(json.dumps(install,indent=2));(S/'runtime-files.json').write_text(json.dumps(files,indent=2))
for n in('VerifierServiceHost.cs','Install-Dell-Verifier.ps1','Install-Dell-Verifier.cmd','Check-Verifier-Install.ps1','Check-Verifier-Install.cmd'):shutil.copyfile(P/n,S/n)
f=S/'Check-Verifier-Install.ps1';f.write_text(f.read_text().replace('$expectedCount=29975','$expectedCount='+str(len(files))))
names=app+['VerifierServiceHost.cs','Install-Dell-Verifier.ps1','Install-Dell-Verifier.cmd','install.json','runtime-files.json']
(S/'installer-hashes.json').write_text(json.dumps({n:sha(S/n)for n in names},indent=2));print('Verifier installer staged; no accounts, credentials or services changed')
