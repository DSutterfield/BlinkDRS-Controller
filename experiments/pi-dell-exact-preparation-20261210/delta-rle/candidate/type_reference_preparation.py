"""Attempt-scoped, exact Type-vector parsing reuse, candidate1.0.0,2026-12-10.

Only immutable raw vector values are cached. Every loader still queries current
rows, quality, confirmation, exclusions, order and support pool independently.
"""
from contextvars import ContextVar
from functools import wraps
import json,os,sys,threading

LIMIT=64*1024**2
_scope=ContextVar('exact_type_vector_preparation',default=None)
last_stats=None

class Preparation:
 def __init__(self,limit=LIMIT):
  if type(limit)is not int or not 0<=limit<=LIMIT:raise ValueError('Invalid Type preparation bound')
  self.limit=limit;self.owner=threading.get_ident();self.values={};self.bytes=0;self.closed=False;self.disabled=False
  self.stats=dict(hits=0,misses=0,peak_bytes=0,limit_bytes=limit,allocation_fallbacks=0,cleared=False)
 def clear(self):self.values.clear();self.bytes=0;self.closed=True;self.stats['cleared']=True
 def pressure(self):self.clear();self.disabled=True;self.stats['allocation_fallbacks']+=1

def scoped_type_references(fn):
 @wraps(fn)
 def call(*args,**kwargs):
  global last_stats
  value=os.environ.get('BLINK_PREPARED_TYPE_REFERENCES','0')
  if value not in('0','1'):raise ValueError('Invalid Type preparation setting')
  if value=='0':return fn(*args,**kwargs)
  if _scope.get()is not None:return fn(*args,**kwargs)
  try:scope=Preparation()
  except MemoryError:return fn(*args,**kwargs)
  token=_scope.set(scope)
  try:return fn(*args,**kwargs)
  finally:scope.clear();last_stats=dict(scope.stats);_scope.reset(token)
 return call

def normalized_reference(raw,normalize):
 scope=_scope.get()
 if scope is None or scope.closed or scope.disabled or scope.owner!=threading.get_ident()or not isinstance(raw,str):return normalize(json.loads(raw))
 try:
  key=(normalize,raw)
  if key in scope.values:
   scope.stats['hits']+=1;return list(scope.values[key])
 except TypeError:return normalize(json.loads(raw))
 except MemoryError:scope.pressure();return normalize(json.loads(raw))
 scope.stats['misses']+=1;value=normalize(json.loads(raw))
 # Charge raw string, complete vector/list/float ownership and mapping overhead.
 size=sys.getsizeof(raw)+sys.getsizeof(value)+sum(sys.getsizeof(v)for v in value)+256
 if scope.bytes+size>scope.limit:return value
 try:scope.values[key]=tuple(value)
 except MemoryError:scope.pressure();return value
 scope.bytes+=size;scope.stats['peak_bytes']=max(scope.stats['peak_bytes'],scope.bytes)
 return value
