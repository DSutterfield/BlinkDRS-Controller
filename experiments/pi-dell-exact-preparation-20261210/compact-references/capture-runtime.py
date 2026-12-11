"""Capture deployed Pi byte inventory without machine configuration."""
from pathlib import Path
import json,hashlib,time,sys
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');R=Path('/home/dan/BlinkDRS-Controller');base=json.loads((P/'old-runtime-inventory.json').read_text());files={};sys.path.insert(0,str(R));import release_info;assert release_info.VERSION=='1.2.140'and release_info.UPDATED=='2026-12-10'
for n,old in base['files'].items():
 b=(R/n).read_bytes();crlf=[i for i,l in enumerate(b.split(b'\n')[:-1])if l.endswith(b'\r')];newlines=b.count(b'\n');mode='lf'if not crlf else'crlf'if len(crlf)==newlines else'mixed';e=dict(sha256=hashlib.sha256(b).hexdigest(),line_endings=mode)
 if mode=='mixed':e['crlf_lines']=crlf
 files[n]=e
out=dict(captured_utc=time.time(),controller_version='1.2.140',helper_version='1.0.63',dell_monitor_version='1.1.3',dell_wrapper_version='1.1.8',dell_proposal_threads=2,dell_transport_version='1.1.6',pi_threads=1,dell_workers=3,files=files)
assert len(files)==175;cfg=json.loads(Path('/home/dan/.local/share/BlinkDRS/pc-helper/config.json').read_text());assert len(cfg['source_sha256'])==172 and all(files[n]['sha256']==h for n,h in cfg['source_sha256'].items())
(P/'pi-runtime.json').write_text(json.dumps(out,indent=2));print('175 deployed source byte fingerprints captured')
