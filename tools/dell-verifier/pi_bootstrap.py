"""Protected verifier SSH account bootstrap1.2.1,2026-12-13; root only."""
from pathlib import Path
import os,sys,json,subprocess,pwd,grp,hashlib,base64,shutil
assert os.geteuid()==0
P=Path(__file__).resolve().parent;CODE=Path('/opt/blinkdrs-verifier-v1');ROOT=Path('/var/lib/blinkdrs-verifier')
def run(args):return subprocess.check_output(args,text=True).strip()
def atomic(p,v):
 t=p.with_name(p.name+'.bootstrap.partial');t.write_text(json.dumps(v,indent=2));t.replace(p)
if CODE.exists()or ROOT.exists():raise SystemExit('Existing verifier installation must be inspected, not replaced')
try:pwd.getpwnam('blink-verifier')
except KeyError:pass
else:raise SystemExit('Existing account must be inspected, not repurposed')
names=['gateway_entry.py','verifier_gateway.py','verifier_wire.py']
pins=json.loads((P/'pi-code-hashes.json').read_text())
assert set(pins)==set(names)and all(hashlib.sha256((P/n).read_bytes()).hexdigest()==pins[n]for n in names)
public=json.loads((P/'role-public-key.json').read_text());parts=public['public_key'].split()
assert len(parts)>=2 and parts[0]=='ssh-ed25519'
fingerprint='SHA256:'+base64.b64encode(hashlib.sha256(base64.b64decode(parts[1],validate=True)).digest()).decode().rstrip('=')
assert fingerprint==public['fingerprint']
assert public['session_id']==0 and public['service_sid'].startswith('S-1-5-80-')
# No global sshd settings/reload and no controller/worker service changes.
subprocess.run(['useradd','--system','--user-group','--home-dir',str(ROOT/'home'),'--no-create-home','--shell','/bin/sh','--password','*','blink-verifier'],check=True)
role=pwd.getpwnam('blink-verifier');producer=pwd.getpwnam('dan')
CODE.mkdir(mode=0o755);ROOT.mkdir(mode=0o755)
for n in names:shutil.copyfile(P/n,CODE/n);os.chmod(CODE/n,0o644)
for rel in('home','home/.ssh'):
 p=ROOT/rel;p.mkdir(mode=0o755)
for rel in('inputs','inputs/jobs','inputs/blobs'):
 p=ROOT/rel;p.mkdir(mode=0o2750);os.chown(p,producer.pw_uid,role.pw_gid);os.chmod(p,0o2750)
# Bulk content stays on the archive SSD, not the nearly-full system card.
store=Path('/home/dan/BlinkDVR/.verifier-object-store-v1')
if store.exists():raise SystemExit('Existing object store must be inspected')
store.mkdir(mode=0o2750);os.chown(store,producer.pw_uid,role.pw_gid);os.chmod(store,0o2750)
target=ROOT/'inputs/blobs';unit=run(['systemd-escape','--path','--suffix=mount',str(target)])
unitfile=Path('/etc/systemd/system')/unit
assert not unitfile.exists()
unitfile.write_text('[Unit]\nDescription=BlinkDRS verifier archive object cache\nRequiresMountsFor=/home/dan/BlinkDVR\n[Mount]\nWhat='+str(store)+'\nWhere='+str(target)+'\nType=none\nOptions=bind\n[Install]\nWantedBy=multi-user.target\n')
subprocess.run(['systemctl','daemon-reload'],check=True);subprocess.run(['systemctl','enable','--now',unit],check=True);assert os.path.ismount(target)
for rel,group,mode in(('state',role.pw_gid,0o700),('results',producer.pw_gid,0o2750)):
 p=ROOT/rel;p.mkdir(mode=mode);os.chown(p,role.pw_uid,group);os.chmod(p,mode)
receiptstore=Path('/home/dan/BlinkDVR/.verifier-receipt-store-v1')
assert not receiptstore.exists();receiptstore.mkdir(mode=0o2750);os.chown(receiptstore,role.pw_uid,producer.pw_gid);os.chmod(receiptstore,0o2750)
resulttarget=ROOT/'results';os.chown(resulttarget,0,0);os.chmod(resulttarget,0)
resultunit=run(['systemd-escape','--path','--suffix=mount',str(resulttarget)])
(Path('/etc/systemd/system')/resultunit).write_text('[Unit]\nDescription=BlinkDRS authenticated verifier archive receipts\nRequiresMountsFor=/home/dan/BlinkDVR\n[Mount]\nWhat='+str(receiptstore)+'\nWhere='+str(resulttarget)+'\nType=none\nOptions=bind\n[Install]\nWantedBy=multi-user.target\n')
subprocess.run(['systemctl','daemon-reload'],check=True);subprocess.run(['systemctl','enable','--now',resultunit],check=True);assert os.path.ismount(resulttarget)
command='/usr/bin/ionice -c 3 /usr/bin/nice -n 19 /usr/bin/prlimit --as=536870912 --cpu=600 --nproc=16 /usr/bin/python3 -I -B '+str(CODE/'gateway_entry.py')+' --root '+str(ROOT)+' --role dell-verifier-v1'
key=ROOT/'home/.ssh/authorized_keys';key.write_text('restrict,command="'+command+'" '+parts[0]+' '+parts[1]+' BlinkDRS-protected-verifier-v1\n');os.chmod(key,0o644)
atomic(ROOT/'gateway.json',dict(version='1.2.1',date_updated='2026-12-13',uid=role.pw_uid,role='dell-verifier-v1',mode='pilot-capable',pilot_id='',pilot_until=0,mount_required=True,key_fingerprint=fingerprint,code_sha256=pins));os.chmod(ROOT/'gateway.json',0o644)
receipt=dict(passed=True,version='1.2.1',date_updated='2026-12-13',uid=role.pw_uid,gid=role.pw_gid,producer_uid=producer.pw_uid,role='dell-verifier-v1',public_fingerprint=fingerprint,code=str(CODE),root=str(ROOT),forced_command=True,new_listener=False,controller_restarted=False,live_acceptance_enabled=False,archive_blob_store=str(store),mount_unit=unit)
atomic(ROOT/'install-receipt.json',receipt);os.chmod(ROOT/'install-receipt.json',0o644)
print(json.dumps(receipt))
