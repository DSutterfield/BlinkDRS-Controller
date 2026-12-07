"""BlinkDRS Dell SSH transport 1.0.0, 2026-12-05. Never copies a Pi password."""
import sys,os,json,time,subprocess,re,hashlib,base64,ipaddress
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P.parent;KEY=ROOT/'keys/id_ed25519';DATA=ROOT/'data'
CFG=json.loads((P/'connection.json').read_text());NO_WINDOW=0x08000000 if os.name=='nt'else 0
def run(args,**kw):
 jobs=None;child=None;timeout=kw.pop('timeout',None);data=kw.pop('input',None)
 if kw:raise ValueError('Unexpected subprocess options')
 install=ROOT/'pilot-install.json'
 if os.name=='nt'and install.exists():
  sys.path.insert(0,str(Path(json.loads(install.read_text())['runtime'])/'source'))
  from pc_helper_background import WindowsJobs
  jobs=WindowsJobs()
 try:
  child=subprocess.Popen(list(map(str,args)),stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=NO_WINDOW)
  if jobs:jobs.add(child.pid)
  stdout,stderr=child.communicate(input=data,timeout=timeout)
  return subprocess.CompletedProcess(args,child.returncode,stdout,stderr)
 except BaseException:
  if child is not None and child.poll()is None:child.kill();child.wait()
  raise
 finally:
  if jobs:jobs.close()
def common(sftp=False):
 assert ipaddress.ip_address(CFG['host']).is_private
 assert re.fullmatch('[a-z_][a-z0-9_-]*',CFG['username'])
 if not KEY.is_file():raise RuntimeError('Dell-specific SSH identity has not been initialized')
 return [P/('sftp.exe'if sftp else'ssh.exe'),'-F','NUL','-P'if sftp else'-p',str(CFG['port']),
  '-oBatchMode=yes','-oIdentitiesOnly=yes','-oIdentityAgent=none','-oPasswordAuthentication=no',
  '-oKbdInteractiveAuthentication=no','-oStrictHostKeyChecking=yes','-oUpdateHostKeys=no',
  '-oGlobalKnownHostsFile=NUL','-oUserKnownHostsFile='+str(P/'known_hosts'),
  '-oHostKeyAlgorithms='+CFG['host_key_type'],'-oConnectTimeout=10',
  '-oServerAliveInterval=15','-oServerAliveCountMax=4','-i',str(KEY)]
def local_data(path):
 p=Path(path).resolve()
 if not p.is_relative_to(DATA.resolve()):raise ValueError('Transport path is outside the helper workspace')
 return p
def remote(path,mode):
 root=CFG['remote_root'].rstrip('/')
 pattern=re.escape(root)+(r'/outgoing/[a-f0-9]{32}/(?:video\.mp4|references\.sqlite)'if mode=='download'else r'/incoming/[a-f0-9]{32}\.partial')
 if not re.fullmatch(pattern,path):raise ValueError('Unexpected helper transfer path')
 return path
def init():
 if os.environ.get('COMPUTERNAME','').upper()!='DRS01_SVR':raise RuntimeError('Initialize only on DRS01_SVR')
 if not KEY.parent.is_dir():raise RuntimeError('Create the protected key directory first')
 if KEY.exists()!=(Path(str(KEY)+'.pub').exists()):raise RuntimeError('Incomplete SSH identity; inspect before retry')
 if not KEY.exists():
  r=run([P/'ssh-keygen.exe','-q','-t','ed25519','-N','','-C','BlinkDRS-Dell-pilot-20261205','-f',KEY],timeout=30)
  if r.returncode:raise RuntimeError('SSH key generation failed: '+r.stderr.decode(errors='replace')[-500:])
 pub=Path(str(KEY)+'.pub').read_text().strip();parts=pub.split();assert parts[0]=='ssh-ed25519'
 print(json.dumps(dict(passed=True,public_key=pub,public_fingerprint='SHA256:'+base64.b64encode(hashlib.sha256(base64.b64decode(parts[1])).digest()).decode().rstrip('='))))
def main():
 args=sys.argv[1:];mode=args[0]if args else''
 if mode=='diagnose':
  r=run([P/'ssh.exe','-V'],timeout=10);print(json.dumps(dict(passed=r.returncode==0,python=sys.executable,ssh_version=r.stderr.decode().strip(),arguments=args[1:])));return
 if mode=='init':init();return
 target=CFG['username']+'@'+CFG['host'];started=time.monotonic();action=None;r=None
 try:
  if mode=='test':
   r=run(common()+['-T',target,'hostname'],timeout=30)
   if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[-1500:])
   print(json.dumps(dict(passed=True,hostname=r.stdout.decode().strip(),host_fingerprint=CFG['fingerprint_sha256'])));return
  if mode in('download','upload'):
   if len(args)!=3:raise ValueError('Invalid transfer arguments')
   if mode=='download':src=remote(args[1],mode);dst=local_data(args[2]).as_posix()
   else:src=local_data(args[1]).as_posix();dst=remote(args[2],mode)
   if any(c in src+dst for c in('\n','\r','"')):raise ValueError('Invalid transfer path characters')
   command=('get'if mode=='download'else'put')+' "'+src+'" "'+dst+'"\n'
   r=run(common(True)+['-q','-b','-',target],input=command.encode(),timeout=1800)
  else:
   if len(args)!=1:raise ValueError('Invalid RPC arguments')
   script=local_data(args[0]);assert script.parent==DATA/'requests'and script.suffix=='.sh'
   data=script.read_bytes();assert len(data)<=131072
   text=data.decode();action='commit'if'"action": "commit"'in text else'rpc'
   r=run(common()+['-T',target,'bash -s'],input=data,timeout=1800)
  if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[-1500:])
  sys.stdout.buffer.write(r.stdout);sys.stdout.buffer.flush()
 except Exception as exc:
  sys.stderr.write(type(exc).__name__+': '+str(exc)+'\n');raise SystemExit(1)
 finally:
  try:
   busy=[]if r is None else[line[:1000]for line in r.stderr.decode(errors='replace').splitlines()if any(t in line.lower()for t in('database is locked','database is busy','database busy','database table is locked','database schema is locked','sqlite_busy','sqlite_locked'))]
   with(P/'transport-events.jsonl').open('a')as f:f.write(json.dumps(dict(utc=time.time(),mode=mode if mode in('test','download','upload')else'rpc',action=action,seconds=time.monotonic()-started,returncode=None if r is None else r.returncode,database_busy_warnings=busy))+'\n')
  except OSError:pass
if __name__=='__main__':main()
