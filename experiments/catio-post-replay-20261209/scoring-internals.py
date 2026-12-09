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
 scope=_SCORE_SCOPE.get()
 if scope is None or not scope.accepts(conn)or not isinstance(raw,str):return normalized(json.loads(raw))
 try:
  cached=scope.samples.get(raw)
  if cached is not None:scope.stats['sample_hits']+=1;return cached
 except MemoryError:scope.pressure();return normalized(json.loads(raw))
 scope.stats['sample_misses']+=1
 # Keep the exact legacy parser, normalization arithmetic and float order.
 value=normalized(json.loads(raw));size=sys.getsizeof(raw)+sys.getsizeof(value)+sum(sys.getsizeof(x)for x in value)+128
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

''
