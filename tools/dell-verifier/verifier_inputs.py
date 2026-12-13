"""Verifier-only revision-pinned gallery 1.1.0, 2026-12-13.

No learning/scoring rule changes. Never truncate a pool to fit a byte budget.
Reference pixels remain in the separately pinned Type export. This gallery
contains the exact vectors/metadata used by native Cat-path verification;
it is NOT a replacement for Pi's authoritative scoring/publication database.
"""
from contextlib import closing
from pathlib import Path
import hashlib,json,sqlite3,time,os
VERSION='1.1.0'
MAX_BYTES=192*1024*1024
MAX_SCOPE=16

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def file_sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def digest_rows(c,sql,args=()):
 h=hashlib.sha256()
 for r in c.execute(sql,args):h.update(repr(tuple(r)).encode())
 return h.hexdigest()

def read_inputs(c,cids):
 from pc_helper_inputs import ELIGIBLE,clip_context,reference_guard,guard_context,publication_context
 from pc_helper_revisions import identity_revision,inference_revision
 scopes={};types=set()
 for cid in cids:
  guard=reference_guard(c,cid);types.update(r[0]for r in guard['rows'])
  scopes[str(cid)]=dict(clip_context=clip_context(c,cid),type_context=guard_context(guard),input_revision=list(inference_revision(c,cid)))
 from pc_helper_inputs import _review_asset
 return dict(schema=1,scope=scopes,review_asset=_review_asset()[0],identity_revision=identity_revision(c),publication_context=publication_context(c)),types

def query_fingerprints(c,cids,*,reuse_queries=True):
 """Match exact native SQL/order, including LIMIT-before-exclude ranking rows.

The equality of these projected SQL inputs is separate from the source's full
guard, which includes pixels intentionally absent from this verifier gallery.
"""
 if not c.in_transaction:
  c.execute('BEGIN')
  try:return query_fingerprints(c,cids,reuse_queries=reuse_queries)
  finally:c.rollback()
 out={};memo={}
 # Only confirmed rows enter every teaching-clip-excluding native query below.
 # Under the caller's snapshot, absent confirmed own rows prove these result
 # sequences identical across those clips. SQL and real arguments stay unchanged.
 empty={cid for cid in cids if not c.execute('SELECT 1 FROM clip_detections WHERE catalog_id=?AND confirmed=1 LIMIT 1',(cid,)).fetchone()}
 def rows(sql,args=(),cid=None,index=0):
  normalized=list(args)
  if cid is not None and cid in empty:normalized[index]=None
  key=(sql,tuple(normalized))
  if reuse_queries and key in memo:return memo[key]
  value=digest_rows(c,sql,args);memo[key]=value;return value
 # Preserve all sample rows rather than changing any eligibility or LIMIT rule.
 for t in ('identities','identity_samples','evaluation_holdout_clips','subject_analysis_exclusions'):
  out[t]=rows('SELECT * FROM '+t+' ORDER BY 1')
 for cid in cids:
  from pc_helper_inputs import ELIGIBLE
  models=[r[0]for r in c.execute('SELECT DISTINCT model_version FROM subject_type_samples ORDER BY model_version')if r[0] is not None]
  # Only models which have eligible Type rows enter native load_references.
  models=[m for m in models if c.execute('SELECT 1 FROM subject_type_samples t JOIN clip_detections d USING(detection_id) WHERE '+ELIGIBLE+' AND t.model_version=? LIMIT 1',(cid,m)).fetchone()]
  for model in models:
   for kind in ('Person','Cat','Dog'):
    args=(cid,kind,model,2048 if kind=='Cat'else 128)
    sql='''SELECT t.*,d.catalog_id FROM subject_type_samples t JOIN clip_detections d USING(detection_id)
      WHERE d.catalog_id NOT IN(SELECT catalog_id FROM evaluation_excluded_clips)
      AND d.confirmed=1 AND d.detection_id NOT IN(SELECT detection_id FROM subject_analysis_exclusions)
      AND d.subject_type=t.subject_type AND d.catalog_id<>? AND t.subject_type=? AND t.model_version=?
      AND t.embedding IS NOT NULL AND t.quality_score>=.2 ORDER BY t.detection_id DESC LIMIT ?'''
    out[str(cid)+':type:'+kind+':'+model]=rows(sql,args,cid=cid)
  out[str(cid)+':veto']=rows('''SELECT d.detection_id,d.subject_type,e.embedding,e.embedding_model,e.quality_score
    FROM clip_detections d JOIN identity_evidence e USING(detection_id)
    WHERE d.confirmed=1 AND d.identity_id IS NULL AND d.subject_type IN('Cat','Dog')
    AND d.detection_id NOT IN(SELECT detection_id FROM subject_analysis_exclusions)
    AND d.catalog_id NOT IN(SELECT catalog_id FROM evaluation_excluded_clips)
    AND d.catalog_id<>? AND e.embedding IS NOT NULL AND e.quality_score>=.2 ORDER BY d.detection_id''',(cid,),cid=cid)
  # Ranking/support LEFT JOIN parent metadata is significant even for exclusions.
  out[str(cid)+':sample-parents']=rows('''SELECT s.*,d.catalog_id,d.confirmed,d.identity_id,d.subject_type,
    d.catalog_id IN(SELECT catalog_id FROM evaluation_excluded_clips) FROM identity_samples s
    LEFT JOIN clip_detections d USING(detection_id) ORDER BY s.sample_id''')
  native_models=[r[0]for r in c.execute('SELECT model_version FROM identity_samples WHERE model_version IS NOT NULL UNION SELECT model_version FROM subject_type_samples WHERE model_version IS NOT NULL ORDER BY 1')]
  for model in native_models:
   for kind in ('Dog','Cat'):
    out[str(cid)+':native-support:'+kind+':'+model]=rows('''select s.identity_id,s.embedding,d.catalog_id from identity_samples s join identities i using(identity_id) left join clip_detections d using(detection_id) where i.active=1 and i.subject_type=? and s.model_version=? and s.quality_score>=.2 and (s.detection_id is null or (d.confirmed=1 and d.identity_id=s.identity_id and d.catalog_id<>? and d.catalog_id not in(select catalog_id from evaluation_excluded_clips)))''',(kind,model,cid),cid=cid,index=2)
    out[str(cid)+':native-veto:'+kind+':'+model]=rows('''select e.embedding from clip_detections d join identity_evidence e using(detection_id) where d.confirmed=1 and d.subject_type=? and d.identity_id is null and d.detection_id not in(select detection_id from subject_analysis_exclusions) and d.catalog_id not in(select catalog_id from evaluation_excluded_clips) and d.catalog_id<>? and e.embedding_model=? and e.quality_score>=.2 and e.embedding is not null''',(kind,cid,model),cid=cid,index=1)
 return out

def export_gallery(db,destination,cids,*,maximum=MAX_BYTES):
 cids=sorted(set(cids));dest=Path(destination)
 if not cids or len(cids)>MAX_SCOPE or any(type(x)is not int or x<=0 for x in cids):raise ValueError('Invalid verifier scope')
 if type(maximum)is not int or not 4096<=maximum<=MAX_BYTES:raise ValueError('Invalid gallery budget')
 if dest.exists():raise FileExistsError('Never replace an existing gallery')
 partial=dest.with_name(dest.name+'.partial')
 if partial.exists():raise FileExistsError('Inspect retained incomplete gallery first')
 started=time.monotonic()
 try:
  with closing(sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True,timeout=2))as src,closing(sqlite3.connect(partial))as dst:
   src.row_factory=sqlite3.Row;dst.row_factory=sqlite3.Row;src.execute('BEGIN')
   binding,type_ids=read_inputs(src,cids);before=query_fingerprints(src,cids)
   dst.execute('PRAGMA page_size=4096');dst.execute('PRAGMA max_page_count='+str(maximum//4096))
   defs=list(src.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY rowid"))
   for r in defs:
    if r['type']=='table':dst.execute(r['sql'])
   def copy(table,query,args=()):
    rows=src.execute(query,args);n=len(rows.description)
    dst.executemany('INSERT INTO '+table+' VALUES('+','.join('?'*n)+')',(tuple(r)for r in rows))
   for table in ('systems','devices','clips','identities','identity_samples','evaluation_holdout_clips','pc_helper_input_revisions','pc_helper_clip_revisions'):
    copy(table,'SELECT * FROM '+table+' ORDER BY 1')
   dids=set(type_ids)
   dids.update(r[0]for r in src.execute('SELECT detection_id FROM identity_samples WHERE detection_id IS NOT NULL'))
   dids.update(r[0]for r in src.execute("SELECT detection_id FROM clip_detections WHERE confirmed=1 AND identity_id IS NULL AND subject_type IN('Cat','Dog')"))
   dids.update(r[0]for r in src.execute('SELECT detection_id FROM subject_analysis_exclusions'))
   own=set()
   for cid in cids:own.update(r[0]for r in src.execute('SELECT detection_id FROM clip_detections WHERE catalog_id=?',(cid,)))
   dids.update(own);ids=sorted(dids)
   for at in range(0,len(ids),800):
    batch=ids[at:at+800];marks=','.join('?'*len(batch))
    copy('clip_detections','SELECT * FROM clip_detections WHERE detection_id IN('+marks+') ORDER BY detection_id',batch)
   copy('subject_analysis_exclusions','SELECT * FROM subject_analysis_exclusions ORDER BY 1')
   for at in range(0,len(type_ids),800):
    batch=sorted(type_ids)[at:at+800]
    copy('subject_type_samples','SELECT * FROM subject_type_samples WHERE detection_id IN('+','.join('?'*len(batch))+') ORDER BY detection_id',batch)
   columns=[r[1]for r in src.execute('PRAGMA table_info(identity_evidence)')]
   for at in range(0,len(ids),800):
    batch=ids[at:at+800]
    rows=src.execute('''SELECT e.* FROM identity_evidence e JOIN clip_detections d USING(detection_id)
      WHERE d.detection_id IN('''+','.join('?'*len(batch))+''') AND
      (d.catalog_id IN('''+','.join('?'*len(cids))+''') OR(d.confirmed=1 AND d.identity_id IS NULL AND d.subject_type IN('Cat','Dog') AND e.embedding IS NOT NULL AND e.quality_score>=.2)) ORDER BY e.detection_id''',(*batch,*cids))
    for r in rows:
     row=dict(r)
     if row['detection_id']not in own:row['crop_jpeg']=b''
     dst.execute('INSERT INTO identity_evidence VALUES('+','.join('?'*len(columns))+')',[row[k]for k in columns])
   for cid in cids:
    for table in ('clip_unknown_motion','identity_rejections'):
     copy(table,'SELECT * FROM '+table+' WHERE catalog_id=? ORDER BY 1',(cid,))
    copy('identity_track_views','SELECT v.* FROM identity_track_views v JOIN clip_detections d USING(detection_id) WHERE d.catalog_id=? ORDER BY v.view_id',(cid,))
   # Views/indexes preserve native queries. No write triggers/jobs/caches copied.
   for kind in ('view','index'):
    for r in defs:
     if r['type']==kind:dst.execute(r['sql'])
   dst.commit()
   assert query_fingerprints(dst,cids)==before,'Verifier projected SQL inputs differ'
   from pc_helper_inputs import clip_context,publication_context
   assert publication_context(dst)==binding['publication_context']
   assert all(clip_context(dst,cid)==binding['scope'][str(cid)]['clip_context']for cid in cids)
   assert not dst.execute('PRAGMA foreign_key_check').fetchone(),'Incomplete verifier parents'
   assert dst.execute('PRAGMA quick_check').fetchone()[0]=='ok'
   binding['query_fingerprints']=before
  if partial.stat().st_size>maximum:raise ValueError('Gallery too large; retain evidence and use native fallback')
  os.replace(partial,dest)
  return dict(version=VERSION,scope='verifier-only-no-reference-pixels',binding=binding,sha256=file_sha(dest),bytes=dest.stat().st_size,seconds=time.monotonic()-started)
 except BaseException:
  # Keep incomplete diagnostic data for inspection. Never touch source catalog.
  raise

def fresh(c,binding):
 """Cheap counter fast path; exact relevant inputs on any counter change.

New clips alone need not rebuild the gallery. Identity/profile edits cannot
reuse path decisions, even if an edited value is later changed back.
"""
 from pc_helper_revisions import identity_revision,inference_revision
 from pc_helper_inputs import clip_context,_review_asset
 if not c.in_transaction:
  c.execute('BEGIN')
  try:return fresh(c,binding)
  finally:c.rollback()
 if _review_asset()[0]!=binding['review_asset']:return False
 if identity_revision(c)!=binding['identity_revision']:return False
 cids=[int(x)for x in binding['scope']]
 if any(clip_context(c,cid)!=v['clip_context']for cid,v in((int(k),v)for k,v in binding['scope'].items())):return False
 if all(list(inference_revision(c,int(cid)))==v['input_revision']for cid,v in binding['scope'].items()):return True
 return query_fingerprints(c,cids)==binding['query_fingerprints']
