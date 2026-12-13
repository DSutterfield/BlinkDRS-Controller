"""Protected role SSH client 1.1.0,2026-12-13. Pinned server, no shell/password."""
from pathlib import Path
import subprocess,threading,base64,time,os,shutil
from verifier_wire import *
class Connection:
 def __init__(self,root,cfg):
  self.root=Path(root);self.seq=0;self.lock=threading.Lock();self.error=(self.root/'data/ssh-errors.log').open('ab')
  import ipaddress
  if not ipaddress.ip_address(cfg['host']).is_private or cfg['username']!='blink-verifier':raise Rejected('Protected verifier destination required')
  args=[str(self.root/'runtime/ssh/ssh.exe'),'-F','NUL','-p',str(cfg['port']),'-oBatchMode=yes','-oIdentitiesOnly=yes','-oIdentityAgent=none','-oPasswordAuthentication=no','-oKbdInteractiveAuthentication=no','-oStrictHostKeyChecking=yes','-oUpdateHostKeys=no','-oGlobalKnownHostsFile=NUL','-oUserKnownHostsFile='+str(self.root/'app/known_hosts'),'-oHostKeyAlgorithms='+cfg['host_key_type'],'-oConnectTimeout=10','-oServerAliveInterval=15','-oServerAliveCountMax=3','-i',str(self.root/'keys/id_ed25519'),'-T',cfg['username']+'@'+cfg['host'],'blink-verifier-v1']
  self.p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.error,creationflags=0x08000000 if os.name=='nt'else 0)
 def rpc(self,op,**values):
  with self.lock:
   self.seq+=1;request=canonical(dict(op=op,seq=self.seq,**values))
   if len(request)>MAX_FRAME:raise Rejected('Request budget')
   self.p.stdin.write(request+b'\n');self.p.stdin.flush();raw=self.p.stdout.readline(MAX_FRAME+1)
   if not raw:raise ConnectionError('Protected verifier SSH connection ended')
   response=decode(raw)
   if response.get('seq')!=self.seq or response.get('ok')is not True:raise Rejected('Protected verifier operation refused')
   return response['value']
 def close(self):
  if self.p.poll()is None:self.p.terminate()
  try:self.p.wait(timeout=5)
  except subprocess.TimeoutExpired:self.p.kill();self.p.wait()
  self.error.close()
 def download(self,job,lease,meta,target):
  target=Path(target)
  if target.exists()and file_sha(target)==meta['sha256']and target.stat().st_size==meta['bytes']:return
  existing=sum(p.stat().st_size for p in target.parent.iterdir()if p.is_file())
  if existing+meta['bytes']>2*1024**3 or shutil.disk_usage(self.root).free<meta['bytes']+3*1024**3:raise Rejected('Private verifier disk budget; existing work retained')
  partial=target.with_name(target.name+'.'+secrets.token_hex(8)+'.partial');offset=0
  with partial.open('xb')as f:
   while offset<meta['bytes']:
    answer=self.rpc('blob',job_id=job['job_id'],lease=lease,sha256=meta['sha256'],offset=offset,length=CHUNK)
    data=base64.b64decode(answer['data'],validate=True)
    if answer['offset']!=offset or answer['total']!=meta['bytes']or not 0<len(data)<=CHUNK:raise Rejected('Truncated/mismatched input chunk')
    f.write(data);offset+=len(data)
   f.flush();os.fsync(f.fileno())
  if offset!=meta['bytes']or file_sha(partial)!=meta['sha256']:raise Rejected('Input fingerprint changed')
  os.replace(partial,target)
def file_sha(p):
 import hashlib
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for b in iter(lambda:f.read(CHUNK),b''):h.update(b)
 return h.hexdigest()


def reuse_local(root,analyzer,job,manifest):
 """Copy only exact leased bytes; never trust helper claims/native results.

The role already has read-only access to these analyzer data directories. The
copy's full size+SHA is checked again before publication and native replay.
 """
 root=Path(root);analyzer=Path(analyzer);token=manifest.get('token','')
 if not JOB.fullmatch(token):raise Rejected('Unsafe analyzer attempt path')
 names={'video':'video.mp4','references':'references.sqlite','packet':'pending-result.json'}
 reused=[]
 for name,filename in names.items():
  meta=job['files'][name];target=root/'data/blobs'/meta['sha256']
  if target.exists():continue
  for slot in range(1,4):
   workspace=analyzer/'data'/('slot-'+str(slot));candidate=workspace/token/filename
   candidates=[candidate]
   if name=='references':candidates.append(workspace/'reference-cache'/(meta['sha256']+'.sqlite'))
   for candidate in candidates:
    try:
     if candidate.is_symlink()or not candidate.is_file()or candidate.stat().st_size!=meta['bytes']:continue
     used=sum(p.stat().st_size for p in target.parent.iterdir()if p.is_file())
     if used+meta['bytes']>2*1024**3 or shutil.disk_usage(root).free<meta['bytes']+3*1024**3:raise Rejected('Local reuse disk bound')
     partial=target.with_name(target.name+'.'+secrets.token_hex(8)+'.partial')
     with candidate.open('rb')as src,partial.open('xb')as dst:
      shutil.copyfileobj(src,dst,CHUNK);dst.flush();os.fsync(dst.fileno())
     if partial.stat().st_size==meta['bytes']and file_sha(partial)==meta['sha256']:
      os.replace(partial,target);reused.append(name);break
     # Untrusted/changed helper bytes remain diagnostic partials; network fallback.
    except OSError:continue
   if target.exists():break
 return reused
