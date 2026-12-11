"""Household candidate ranking1.1.0,2026-12-09: scoped exact preparation."""
import hashlib,json,math
_CACHE={}
"""Attempt-scoped gallery preparation, 1.0.0, 2026-12-09."""
from contextvars import ContextVar
from functools import wraps
import os,sys,threading
_SCORE_SCOPE=ContextVar('identity_score_preparation',default=None)
_SCORE_SAMPLE_LIMIT=128*1024**2
class ScoringPreparation:
 def __init__(self,conn,catalog_id,limit=_SCORE_SAMPLE_LIMIT):
  if type(limit)is not int or not 0<=limit<=_SCORE_SAMPLE_LIMIT:raise ValueError('Invalid scoring preparation bound')
  self.conn=conn;self.catalog_id=catalog_id;self.owner=threading.get_ident();self.limit=limit;self.samples={};self.heads={};self.bytes=0;self.disabled=False;self.closed=False;self.stats=dict(sample_hits=0,sample_misses=0,head_hits=0,head_misses=0,peak_owned_sample_bytes=0,allocation_fallbacks=0,cleared=False)
 def accepts(self,conn):return not self.disabled and not self.closed and self.conn is conn and self.owner==threading.get_ident()
 def clear(self):self.samples.clear();self.heads.clear();self.bytes=0;self.closed=True;self.stats['cleared']=True
 def pressure(self):self.clear();self.disabled=True;self.stats['allocation_fallbacks']+=1

def scoped_scoring(fn):
 @wraps(fn)
 def call(conn,catalog_id,*args,**kwargs):
  value=os.environ.get('BLINK_PREPARED_IDENTITY_SCORING','0')
  if value not in('0','1'):raise ValueError('Invalid prepared scoring setting')
  if value=='0':return fn(conn,catalog_id,*args,**kwargs)
  parent=_SCORE_SCOPE.get()
  try:scope=ScoringPreparation(conn,catalog_id)if parent is None else None
  except MemoryError:scope=None
  token=_SCORE_SCOPE.set(scope)
  try:return fn(conn,catalog_id,*args,**kwargs)
  finally:
   if scope is not None:scope.clear()
   _SCORE_SCOPE.reset(token)
 return call

def normalized_reference(conn,raw):
 from identity_analysis import normalized
 from type_reference_preparation import normalized_reference as exact_parse
 scope=_SCORE_SCOPE.get()
 if scope is None or not scope.accepts(conn)or not isinstance(raw,str):return exact_parse(raw,normalized)
 try:
  cached=scope.samples.get(raw)
  if cached is not None:scope.stats['sample_hits']+=1;return cached
 except MemoryError:scope.pressure();return exact_parse(raw,normalized)
 scope.stats['sample_misses']+=1
 # Keep the exact legacy parser, normalization arithmetic and float order.
 value=exact_parse(raw,normalized);size=sys.getsizeof(raw)+sys.getsizeof(value)+sum(sys.getsizeof(x)for x in value)+128
 if scope.bytes+size>scope.limit:return value
 try:
  frozen=tuple(value);scope.samples[raw]=frozen
 except MemoryError:scope.pressure();return value
 # Tuple storage is no larger than the temporary legacy list charged above.
 scope.bytes+=size;scope.stats['peak_owned_sample_bytes']=max(scope.stats['peak_owned_sample_bytes'],scope.bytes)
 return frozen

def _drop_prepared_heads():
 scope=_SCORE_SCOPE.get()
 if scope is not None and scope.owner==threading.get_ident():scope.heads.clear()

def _rank_candidates(conn,kind,model,vector,exclude_clip=None,*,prepared_head=False):
 if kind not in ('Cat','Dog') or not model or not model.startswith('dinov2-small-cls-v1:') or vector is None or len(vector)!=384:return []
 import numpy as np
 from identity_analysis import normalized
 query=np.array(normalized(vector));raw=list(conn.execute('''SELECT s.sample_id,s.identity_id,s.embedding,d.catalog_id,i.name
  FROM identity_samples s JOIN identities i USING(identity_id) LEFT JOIN clip_detections d USING(detection_id)
  WHERE i.active=1 AND i.subject_type=? AND s.model_version=? AND s.quality_score>=.2
  AND (s.detection_id IS NULL OR (d.confirmed=1 AND d.catalog_id NOT IN (SELECT catalog_id FROM evaluation_excluded_clips))) ORDER BY s.sample_id LIMIT2000'''.replace('LIMIT2000','LIMIT 2000'),(kind,model)))
 rows=[]
 for row in raw:
  if exclude_clip is not None and row['catalog_id']==exclude_clip:continue
  try:v=normalized_reference(conn,row['embedding'])
  except (TypeError,ValueError):continue
  if len(v)==384:rows.append((row,np.array(v)))
 names=sorted({r['identity_id'] for r,v in rows})
 if len(names)<2 or len(rows)<6:return []
 key=hashlib.sha256(repr([(r['sample_id'],r['identity_id'],r['catalog_id'],r['embedding'],r['name']) for r,v in rows]).encode()).hexdigest()
 cachekey=(kind,model,key)
 if cachekey in _CACHE:head=_CACHE[cachekey]
 else:
  from collections import Counter
  counts=Counter((r['identity_id'],r['catalog_id'] if r['catalog_id'] is not None else 'photo:'+str(r['sample_id'])) for r,v in rows)
  sources={n:len({source for identity,source in counts if identity==n}) for n in names};w=np.array([1/(sources[r['identity_id']]*counts[(r['identity_id'],r['catalog_id'] if r['catalog_id'] is not None else 'photo:'+str(r['sample_id']))]) for r,v in rows]);w*=len(w)/w.sum()
  x=np.array([v for r,v in rows]);y=np.array([[float(r['identity_id']==n) for n in names] for r,v in rows]);xm=np.average(x,axis=0,weights=w);ym=np.average(y,axis=0,weights=w);a=(x-xm)*np.sqrt(w[:,None]);b=(y-ym)*np.sqrt(w[:,None])
  from ridge_solver import coefficients
  coef=coefficients(a,b)
  head=(names,xm,ym,coef,rows)
  if len(_CACHE)>=16:_CACHE.clear();_drop_prepared_heads()
  _CACHE[cachekey]=head
 # Return this exact gallery's immutable head to bounded background scorers.
 # They must not search or clear the shared process cache by model/name alone.
 if prepared_head:return head
 names,xm,ym,coef,rows=head;values=(query-xm)@coef+ym;results=[]
 for n,value in zip(names,values):
  own=[(r,v) for r,v in rows if r['identity_id']==n];results.append(dict(identity_id=n,name=own[0][0]['name'],score=float(value),reference_clips=len({r['catalog_id'] for r,v in own if r['catalog_id'] is not None}),nearest=float(max(query@v for r,v in own))))
 return sorted(results,key=lambda r:r['score'],reverse=True)
def rank_candidates(conn,kind,model,vector,exclude_clip=None,*,prepared_head=False):
 scope=_SCORE_SCOPE.get()
 if scope is None or not scope.accepts(conn)or type(exclude_clip)is not type(scope.catalog_id)or exclude_clip!=scope.catalog_id:
  return _rank_candidates(conn,kind,model,vector,exclude_clip,prepared_head=prepared_head)
 if kind not in ('Cat','Dog') or not model or not model.startswith('dinov2-small-cls-v1:') or vector is None or len(vector)!=384:return []
 import numpy as np
 from identity_analysis import normalized
 query=np.array(normalized(vector))
 try:key=(kind,model,exclude_clip);entry=scope.heads.get(key)
 except MemoryError:
  scope.pressure();return _rank_candidates(conn,kind,model,vector,exclude_clip,prepared_head=prepared_head)
 if entry is not None and(entry[0]is None or _CACHE.get(entry[0])is entry[1]):
  scope.stats['head_hits']+=1;head=entry[1]
 else:
  scope.heads.pop(key,None);scope.stats['head_misses']+=1
  head=_rank_candidates(conn,kind,model,vector,exclude_clip,prepared_head=True)
  cachekey=next((k for k,v in _CACHE.items()if v is head),None)
  try:
   if len(scope.heads)>=16:scope.heads.clear()
   scope.heads[key]=(cachekey,head)
  except MemoryError:scope.pressure()
 if not head:return []
 if prepared_head:return head
 names,xm,ym,coef,rows=head;values=(query-xm)@coef+ym;results=[]
 for n,value in zip(names,values):
  own=[(r,v) for r,v in rows if r['identity_id']==n];results.append(dict(identity_id=n,name=own[0][0]['name'],score=float(value),reference_clips=len({r['catalog_id'] for r,v in own if r['catalog_id'] is not None}),nearest=float(max(query@v for r,v in own))))
 return sorted(results,key=lambda r:r['score'],reverse=True)
def store_candidates(conn,did,kind,model,vector,catalog_id,ranks=None):
 if ranks is None:ranks=rank_candidates(conn,kind,model,vector,catalog_id)
 conn.execute('DELETE FROM identity_candidates WHERE detection_id=?',(did,))
 for index,r in enumerate(ranks[:3]):conn.execute('INSERT INTO identity_candidates(detection_id,identity_id,rank,score,method) VALUES(?,?,?,?,?)',(did,r['identity_id'],index+1,r['score'],'household-ridge-v1-possible'))
 return ranks
def dog_recommendation(conn,item,catalog_id):
 from dog_identity import recommend_identity
 return recommend_identity(conn,item,catalog_id)
