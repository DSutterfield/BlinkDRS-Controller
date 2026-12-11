"""Private publication-only capture1.1.0. NOT a pixel replay or timing trial.

Decode only recorded native outputs whose original hashes match. Restore local
group certificates and the unchanged frozen Dog epoch only for private rollback
publication, then require its ENTIRE semantic hash to match the already recorded
native publication hash. No scoring/recognition is recomputed, and no live DB is
opened. A hash mismatch is a diagnostic failure, never an authority override.
"""
from pathlib import Path
from contextlib import closing
import os,sys,json,sqlite3,re
P=Path(__file__).resolve().parent
if os.name=='nt':
 R=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\runtime');sys.path[:0]=[str(R/'lib'),str(R/'http'),str(R/'source')]
else:sys.path.insert(0,'/home/dan/BlinkDRS-Controller')
os.environ.update(json.loads((P/'route-flags.json').read_text()));os.environ['BLINK_ROUTE_VALIDATION_CACHE_AUDIT_DIR']=''
from pc_helper_wire import decode,canonical,encode_rows,sha
from pc_helper_inputs import publication_context
from identity_analysis import publish_prepared
from cat_presence_policy import certify
from dog_review_revision import revision as dog_revision
host=sys.argv[1];cid=int(sys.argv[2]);F=Path(sys.argv[3]);run=Path(sys.argv[4]);assert host in('pi','dell')and 'blink_catalog.db'not in str(F)
result=json.loads((run/'result.json').read_text());assert result['passed']and result['catalog_id']==cid;m=json.loads((F/str(cid)/'manifest.json').read_text());packet=json.loads((F/str(cid)/'pending-result.json').read_text());rec=json.loads((run/'recovered-values.json').read_text());prepared_values=json.loads((run/'prepared-values.json').read_text());assert sha(canonical(rec))==result['recovered_sha256']and sha(canonical(prepared_values))==result['prepared_sha256']
def unpack(values):
 stub=dict(packet,observations=values);_,decoded=decode(canonical(stub));assert canonical(encode_rows(decoded,True))==canonical(values);return decoded
observations=unpack(rec);by={t['key']:t for t in observations}
for keys in{tuple(t.get('_review_link_keys')or[t['key']])for t in observations}:
 if len(keys)>1:certify([by[k]for k in keys],m['video_sha256'])
items=unpack([v['item']for v in prepared_values]);db=F/'scoring.sqlite';out={}
with closing(sqlite3.connect(db,timeout=2))as c:
 c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');before=publication_context(c);assert before==result['publication_context_sha256'];assert c.execute('SELECT count(*)FROM clip_detections WHERE catalog_id=?',(cid,)).fetchone()[0]==0
 epoch=dog_revision(c,cid);prepared=[]
 for item,value in zip(items,prepared_values):
  proposal=value['cat_review']
  if proposal:
   order=('detection_id','suggested_identity_id','suggested_name','suggestion_tier','review_required');proposal={k:proposal[k]for k in order if k in proposal}|{k:v for k,v in proposal.items()if k not in order}
  item['_cat_review']=proposal;item['_dog_review']=value['dog_review']
  if item['subject_type']=='Dog':item['_dog_review_revision']=epoch
  prepared.append((item,value['identity_id'],value['similarity'],value['ranks']))
 c.execute('SAVEPOINT private_capture')
 try:
  publish_prepared(c,cid,m['video_sha256'],observations,prepared);dids=[r[0]for r in c.execute('SELECT detection_id FROM clip_detections WHERE catalog_id=?',(cid,))]
  for table, in c.execute("SELECT name FROM sqlite_master WHERE type='table'AND name NOT LIKE 'sqlite_%'ORDER BY name"):
   assert re.fullmatch('[A-Za-z_][A-Za-z0-9_]*',table);cols=[r[1]for r in c.execute('PRAGMA table_info('+table+')')]
   if 'detection_id'in cols:where='detection_id IN('+','.join('?'for _ in dids)+')';args=dids
   elif 'catalog_id'in cols:where='catalog_id=?';args=(cid,)
   else:continue
   def value(v):return dict(bytes_sha256=sha(v),bytes=len(v))if isinstance(v,bytes)else v
   rows=[{k:value(r[k])for k in r.keys()if k not in('created_at','updated_at')}for r in c.execute('SELECT *FROM '+table+' WHERE '+where,args)];out[table]=sorted(rows,key=lambda r:canonical(r))
 finally:c.execute('ROLLBACK TO private_capture');c.execute('RELEASE private_capture')
 assert publication_context(c)==before and c.execute('SELECT count(*)FROM clip_detections WHERE catalog_id=?',(cid,)).fetchone()[0]==0
digest=sha(canonical(out));proof=dict(passed=digest==result['publication_sha256'],original_native_publication_hash_matched=digest==result['publication_sha256'],catalog_id=cid,host=host,publication_sha256=digest,no_scoring_or_pixel_replay=True,no_live_publication=True,timings_not_used=True)
(run/'publication-capture-proof.json').write_text(json.dumps(proof,indent=2));assert proof['passed'],'Private capture must match the original native publication hash'
(run/'publication-values.json').write_bytes(canonical(out));print(json.dumps(proof),flush=True)
