"""Verifier package/connection wire 1.1.0, 2026-12-13. No executable inputs."""
from pathlib import Path
import hashlib,json,re,time,secrets,os
VERSION='1.1.0';MAX_FRAME=48*1024*1024;MAX_RESULT=40*1024*1024;CHUNK=1024*1024
MAX_TOTAL=256*1024*1024
HEX=re.compile(r'^[a-f0-9]{64}$');JOB=re.compile(r'^[a-f0-9]{32}$')
NAMES={'video','references','gallery','packet','manifest'}
class Rejected(ValueError):pass
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def decode(b,maximum=MAX_FRAME):
 if type(b)is not bytes or len(b)>maximum:raise Rejected('Frame size/type')
 def unique(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise Rejected('Duplicate field')
   out[k]=v
  return out
 try:return json.loads(b,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(Rejected('Nonfinite JSON')))
 except (ValueError,TypeError,RecursionError)as e:raise Rejected('Malformed frame')from e
def integer(x,low,high):
 if type(x)is not int or not low<=x<=high:raise Rejected('Integer bounds')
 return x
def valid_job(j,now=None):
 try:
  if set(j)!={'schema','version','job_id','nonce','kind','issued','expires','binding','files'}:raise Rejected('Job shape')
  if type(j['schema'])is not int or j['schema']!=1 or j['version']not in(VERSION,'1.0.0') or not JOB.fullmatch(j['job_id'])or not HEX.fullmatch(j['nonce']):raise Rejected('Job schema/id')
  # A qualification service cannot silently become a production receiver.
  if j['kind']not in('qualification','live-pilot'):raise Rejected('Unrecognized verification kind')
  if j['kind']=='live-pilot':
   if j['version']!=VERSION or j['binding'].get('retrospective_reference_rebind')is not False or not JOB.fullmatch(j['binding'].get('pilot_id','')):raise Rejected('Live pilot grant required')
   for k in('packet','manifest'):
    if j['binding'].get(k+'_sha256')!=j['files'][k]['sha256']:raise Rejected('Live file binding')
  integer(j['issued'],0,2**53);integer(j['expires'],j['issued']+1,j['issued']+3600)
  if now is not None and not j['issued']-5<=now<j['expires']:raise Rejected('Expired/future job')
  if set(j['files'])!=NAMES or not isinstance(j['binding'],dict):raise Rejected('Input set')
  total=0
  for name,v in j['files'].items():
   if set(v)!={'sha256','bytes'}or not HEX.fullmatch(v['sha256']):raise Rejected('Blob binding')
   total+=integer(v['bytes'],1,192*1024*1024 if name=='gallery'else 64*1024*1024)
  if total>MAX_TOTAL:raise Rejected('Package too large; retain original work')
  return j
 except Rejected:raise
 except (TypeError,KeyError,ValueError,AttributeError)as e:raise Rejected('Malformed job')from e
def new_job(binding,files,now=None,kind='qualification'):
 now=int(time.time()if now is None else now)
 # Freeze caller mappings so subsequent in-place changes cannot change a grant.
 return valid_job(decode(canonical(dict(schema=1,version=VERSION,job_id=secrets.token_hex(16),nonce=secrets.token_hex(32),kind=kind,issued=now,expires=now+3600,binding=binding,files=files))),now)
def bound_result(result,j):
 try:
  if len(canonical(result))>MAX_RESULT or set(result)!={'schema','job_id','nonce','binding','rows','capabilities','runtime'}:raise Rejected('Result shape/budget')
  if type(result['schema'])is not int or result['schema']!=1 or result['job_id']!=j['job_id']or result['nonce']!=j['nonce']or canonical(result['binding'])!=canonical(j['binding']):raise Rejected('Result input binding')
  if not isinstance(result['rows'],list)or len(result['rows'])>256:raise Rejected('Result row bound')
  if not isinstance(result['capabilities'],dict)or not isinstance(result['runtime'],dict):raise Rejected('Result evidence shape')
  if result['runtime']!=j['binding']['runtime']:raise Rejected('Verifier runtime changed')
  return result
 except Rejected:raise
 except (TypeError,KeyError,ValueError,RecursionError)as e:raise Rejected('Malformed result')from e
def atomic(path,value):
 path=Path(path);tmp=path.with_name(path.name+'.'+secrets.token_hex(8)+'.partial')
 with tmp.open('xb')as f:f.write(canonical(value));f.flush();os.fsync(f.fileno())
 os.replace(tmp,path)
