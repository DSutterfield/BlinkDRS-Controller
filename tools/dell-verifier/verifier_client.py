"""Protected verifier client1.2.1,2026-12-14; accepted-only input cleanup."""
"""Protected role SSH client 1.2.0,2026-12-14. Pinned server, no shell/password."""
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


def cleanup_accepted(root,connection):
 """Reclaim only server-archived duplicates in this protected service's data."""
 root=Path(root).resolve();base=(root/'data/jobs').resolve();folders=[];stats=dict(archived_jobs=0,reclaimed_blob_bytes=0,retained_outputs=0)
 if not base.exists():return stats
 for folder in sorted(base.iterdir(),key=lambda p:p.stat().st_mtime):
  if not JOB.fullmatch(folder.name):continue
  if folder.is_symlink()or getattr(folder,'is_junction',lambda:False)()or folder.resolve().parent!=base:raise Rejected('Unsafe private job cleanup path')
  try:j=valid_job(decode((folder/'job.json').read_bytes()),None)
  except(OSError,ValueError):continue
  if j['job_id']!=folder.name:raise Rejected('Private job directory binding')
  folders.append((folder,j))
  if len(folders)>=64:break
 if not folders:return stats
 try:answer=connection.rpc('retention',job_ids=[j['job_id']for _,j in folders])
 except Exception:stats['unavailable']=True;return stats
 acks={r['job_id']:r for r in answer['jobs']};eligible=set()
 for folder,j in folders:
  ack=acks.get(j['job_id'],{})
  if not ack.get('accepted'):continue
  packet_sha=j['binding'].get('packet_sha256')
  if not isinstance(packet_sha,str)or not HEX.fullmatch(packet_sha)or ack.get('packet_sha256')!=packet_sha or ack.get('nonce')!=j['nonce']:raise Rejected('Acceptance cleanup binding')
  result_path=folder/'result.json'
  if not ack['archived']:
   if not(folder/'receipt.json').exists():
    result=bound_result(decode(result_path.read_bytes()),j)if result_path.exists()else None;receipt=connection.rpc('retain_completed',job_id=j['job_id'],result=result)
    if receipt['state']!='retained'or(result is not None and receipt['sha256']!=sha(canonical(result))):raise Rejected('Retained completion acknowledgement')
    atomic(folder/'receipt.json',receipt);stats['retained_outputs']+=1
   continue
  if not HEX.fullmatch(ack.get('archive_sha256','')):raise Rejected('Durable archive proof required')
  if result_path.exists():
   result=bound_result(decode(result_path.read_bytes()),j)
   if sha(canonical(result))!=ack['result_sha256']:raise Rejected('Archive differs from completed private result')
  # Local result/proof data now has a durable, exact protected archive on Pi.
  kept=root/'data/retained';kept.mkdir(exist_ok=True);atomic(kept/(j['job_id']+'.json'),dict(job_id=j['job_id'],packet_sha256=ack['packet_sha256'],result_sha256=ack['result_sha256'],archive_sha256=ack['archive_sha256']))
  target=folder.resolve()
  if target.parent!=base or folder.is_symlink()or getattr(folder,'is_junction',lambda:False)():raise Rejected('Cleanup escaped private jobs')
  for parent,dirs,files in os.walk(target,followlinks=False):
   for name in dirs+files:
    p=Path(parent)/name
    if p.is_symlink()or getattr(p,'is_junction',lambda:False)()or not p.resolve().is_relative_to(target):raise Rejected('Reparse point in private job')
  def writable_remove(fn,path,exc):
   p=Path(path)
   if p.is_symlink()or not p.resolve().is_relative_to(target):raise Rejected('Unsafe read-only cleanup path')
   p.chmod(0o700);fn(path)
  shutil.rmtree(target,onerror=writable_remove);eligible.update(m['sha256']for m in j['files'].values());stats['archived_jobs']+=1
 referenced=set()
 for folder in base.iterdir():
  if not JOB.fullmatch(folder.name):continue
  try:referenced.update(m['sha256']for m in valid_job(decode((folder/'job.json').read_bytes()),None)['files'].values())
  except Exception:raise Rejected('Cannot prove private blob unreferenced')
 blobroot=(root/'data/blobs').resolve()
 for h in eligible-referenced:
  p=blobroot/h
  if not HEX.fullmatch(h)or p.resolve().parent!=blobroot or p.is_symlink():raise Rejected('Unsafe private blob cleanup')
  if p.exists():stats['reclaimed_blob_bytes']+=p.stat().st_size;p.chmod(0o600);p.unlink()
 kept=root/'data/retained'
 if kept.exists():
  entries=sorted(kept.glob('*.json'),key=lambda p:p.stat().st_mtime)
  for p in entries[:-1024]:
   if JOB.fullmatch(p.stem)and not p.is_symlink():p.unlink() # Duplicate pointers only; full Pi archive is retained.
 return stats


def publish_public(root,name,value):
 """Observation locks must not abort private analysis or completed submission."""
 if name not in('status.json','cache-status.json'):raise Rejected('Public metadata filename')
 for attempt in range(4):
  try:atomic(Path(root)/'public'/name,value);return True
  except OSError:time.sleep(.05*(attempt+1))
 return False



def cleanup_retained_inputs(root,connection):
 """Retire old input copies only after an exact durable Root archive ACK.

Failed local reuse/download partials are input copies, never result.json.
Unfinished/unknown job inputs remain pinned, including shared gallery objects.
 """
 root=Path(root).resolve();blobs=(root/'data/blobs').resolve();kept=root/'data/retained';base=(root/'data/jobs').resolve();stats=dict(reclaimed_orphan_bytes=0,reclaimed_partial_files=0)
 if not blobs.exists()or not kept.exists():return stats
 pointers=[]
 for p in sorted(kept.glob('*.json'),key=lambda p:p.stat().st_mtime):
  if not JOB.fullmatch(p.stem)or p.is_symlink():continue
  v=decode(p.read_bytes(),65536)
  if v.get('job_id')!=p.stem:raise Rejected('Retained pointer identity')
  pointers.append((p,v))
  if len(pointers)>=64:break
 if not pointers:return stats
 try:answer=connection.rpc('retention',job_ids=[v['job_id']for _,v in pointers])
 except Exception:stats['orphan_cleanup_unavailable']=True;return stats
 acks={v['job_id']:v for v in answer['jobs']};eligible=set()
 for p,v in pointers:
  ack=acks.get(v['job_id'],{})
  if not ack.get('accepted')or not ack.get('archived'):continue
  if any(ack.get(k)!=v.get(k)for k in('packet_sha256','result_sha256','archive_sha256')):raise Rejected('Retained input archive proof changed')
  files=ack.get('input_files')
  if files is None:continue # Older gateway remains compatible; no unsafe cleanup.
  if set(files)!=NAMES:raise Rejected('Archived input names')
  total=0
  for meta in files.values():
   if set(meta)!={'sha256','bytes'}or not isinstance(meta['sha256'],str)or not HEX.fullmatch(meta['sha256']):raise Rejected('Archived input hash')
   total+=integer(meta['bytes'],1,192*1024**2);eligible.add(meta['sha256'])
  if total>MAX_TOTAL:raise Rejected('Archived input budget')
  p.touch() # Rotate the bounded64-pointer sweep; full archive stays on Pi.
 referenced=set()
 for folder in base.iterdir():
  if not JOB.fullmatch(folder.name):continue
  if folder.is_symlink()or getattr(folder,'is_junction',lambda:False)()or folder.resolve().parent!=base:raise Rejected('Unsafe input pin directory')
  try:referenced.update(m['sha256']for m in valid_job(decode((folder/'job.json').read_bytes()),None)['files'].values())
  except Exception:raise Rejected('Cannot prove archived input unreferenced')
 import re,stat
 partial=re.compile(r'^([a-f0-9]{64})\.[a-f0-9]{16}\.partial$')
 for p in blobs.iterdir():
  match=partial.fullmatch(p.name);h=match.group(1)if match else p.name if HEX.fullmatch(p.name)else None
  if h not in eligible-referenced:continue
  if p.is_symlink()or getattr(p,'is_junction',lambda:False)()or p.resolve().parent!=blobs or not stat.S_ISREG(p.lstat().st_mode):raise Rejected('Unsafe retained input cleanup')
  stats['reclaimed_orphan_bytes']+=p.stat().st_size;stats['reclaimed_partial_files']+=bool(match);p.chmod(0o600);p.unlink()
 return stats


def cache_usage(root):
 files=[p for p in(Path(root)/'data/blobs').iterdir()if p.is_file()];return dict(blob_cache_bytes=sum(p.stat().st_size for p in files),partial_bytes=sum(p.stat().st_size for p in files if p.name.endswith('.partial')),blob_cache_limit_bytes=2*1024**3)
