"""Candidate ranking 1.0.1, 2026-12-06: fresh-row keyed preparation reuse."""
import hashlib,json,math
_CACHE={}
def rank_candidates(conn,kind,model,vector,exclude_clip=None,*,prepared_head=False):
 if kind not in ('Cat','Dog') or not model or not model.startswith('dinov2-small-cls-v1:') or vector is None or len(vector)!=384:return []
 import numpy as np
 from identity_analysis import normalized
 query=np.array(normalized(vector));raw=list(conn.execute('''SELECT s.sample_id,s.identity_id,s.embedding,d.catalog_id,i.name
  FROM identity_samples s JOIN identities i USING(identity_id) LEFT JOIN clip_detections d USING(detection_id)
  WHERE i.active=1 AND i.subject_type=? AND s.model_version=? AND s.quality_score>=.2
  AND (s.detection_id IS NULL OR (d.confirmed=1 AND d.catalog_id NOT IN (SELECT catalog_id FROM evaluation_excluded_clips))) ORDER BY s.sample_id LIMIT2000'''.replace('LIMIT2000','LIMIT 2000'),(kind,model)))
 raw=[r for r in raw if exclude_clip is None or r['catalog_id']!=exclude_clip]
 # Always query current eligibility/data first. Cache only deterministic
 # preparation, never catalog decisions, and retain the original math/order.
 key=hashlib.sha256(repr([(r['sample_id'],r['identity_id'],r['catalog_id'],r['embedding'],r['name'])for r in raw]).encode()).hexdigest()
 cachekey=(kind,model,key)
 if cachekey in _CACHE:head=_CACHE[cachekey]
 else:
  rows=[]
  for row in raw:
   try:v=normalized(json.loads(row['embedding']))
   except (TypeError,ValueError):continue
   if len(v)==384:rows.append((row,np.array(v)))
  names=sorted({r['identity_id'] for r,v in rows})
  if len(names)<2 or len(rows)<6:return []
  from collections import Counter
  counts=Counter((r['identity_id'],r['catalog_id'] if r['catalog_id'] is not None else 'photo:'+str(r['sample_id'])) for r,v in rows)
  sources={n:len({source for identity,source in counts if identity==n}) for n in names};w=np.array([1/(sources[r['identity_id']]*counts[(r['identity_id'],r['catalog_id'] if r['catalog_id'] is not None else 'photo:'+str(r['sample_id']))]) for r,v in rows]);w*=len(w)/w.sum()
  x=np.array([v for r,v in rows]);y=np.array([[float(r['identity_id']==n) for n in names] for r,v in rows]);xm=np.average(x,axis=0,weights=w);ym=np.average(y,axis=0,weights=w);a=(x-xm)*np.sqrt(w[:,None]);b=(y-ym)*np.sqrt(w[:,None])
  from ridge_solver import coefficients
  coef=coefficients(a,b)
  head=(names,xm,ym,coef,rows)
  if len(_CACHE)>=16:_CACHE.clear()
  _CACHE[cachekey]=head
 # Return this exact gallery's immutable head to bounded background scorers.
 # They must not search or clear the shared process cache by model/name alone.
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
