"""Pi verifier receipt/freshness reader1.1.0,2026-12-14. Never commits."""
from pathlib import Path
import os,stat
from verifier_wire import *
def read_receipt(root,jid,expected_uid):
 if not isinstance(jid,str)or not JOB.fullmatch(jid):raise Rejected('Invalid receipt id')
 root=Path(root).resolve();p=root/'results'/(jid+'.json')
 fd=os.open(p,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
 try:
  meta=os.fstat(fd)
  if not stat.S_ISREG(meta.st_mode)or meta.st_uid!=expected_uid or meta.st_mode&0o022 or meta.st_size>MAX_FRAME:raise Rejected('Unprotected verifier receipt')
  with os.fdopen(fd,'rb',closefd=False)as f:receipt=decode(f.read(MAX_FRAME+1))
 finally:os.close(fd)
 if receipt.get('late_retention_only'):raise Rejected('Late retained evidence is not a live acceptance proof')
 j=valid_job(decode((root/'inputs/jobs'/(jid+'.json')).read_bytes()),time.time())
 if receipt['role']!='dell-verifier-v1'or receipt['job_id']!=jid or receipt['nonce']!=j['nonce']or canonical(receipt['binding'])!=canonical(j['binding']):raise Rejected('Verifier receipt authority/binding')
 result=bound_result(receipt['result'],j)
 if sha(canonical(result))!=receipt['result_sha256']:raise Rejected('Verifier receipt changed')
 return j,result
def validate_current(c,j,manifest,gallery_binding):
 """Caller re-fences revisions in Pi's final transaction; this never publishes."""
 from verifier_inputs import fresh
 from pc_helper_inputs import clip_context,validate_reference_guard
 cid=j['binding']['catalog_id']
 if not c.in_transaction:
  c.execute('BEGIN')
  try:return validate_current(c,j,manifest,gallery_binding)
  finally:c.rollback()
 if j['binding']['gallery_binding_sha256']!=sha(canonical(gallery_binding)):raise Rejected('Different gallery binding')
 if clip_context(c,cid)!=manifest['clip_context_sha256']or not validate_reference_guard(c,cid,manifest['reference_guard'])or not fresh(c,gallery_binding):raise Rejected('Verifier inputs are stale; keep original evidence for fresh/native verification')
 return True
