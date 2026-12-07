from pathlib import Path
import sys,os,json,time,sqlite3,shutil,hashlib,traceback
from contextlib import closing
from unittest.mock import patch
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'source'));os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',BLINK_SOURCE_FFMPEG=str(P/'source/source-renderer/ffmpeg'),BLINK_POSSIBLE_ID_ZOOM='0',BLINK_SHADOW_ADJUSTMENT='0',BLINK_MOTION_PRESENCE_DISCOVERY='0');cfg=json.loads((P/'config.json').read_text())
from pc_helper_background import route_environment
os.environ.update(json.loads((P/'route-environment.json').read_text()));cfg['contract']=json.loads((P/'inputs/40019-manifest.json').read_text())['contract'];os.environ['BLINK_SOURCE_FFMPEG']=str(P/'source/source-renderer/ffmpeg')
from pc_helper_queue import Coordinator
from pc_helper_wire import sha,canonical
from identity_store import get_clip_identities,assign_identity
from pc_helper_route_transfer import validate_evidence
import pc_helper_route_transfer as transfer,identity_analysis
actors_main=json.loads((P/'main-truth.json').read_text());gold=json.loads((P/'primary-gold.json').read_text());sources={};real=transfer.replay

def audited(*args,**kw):
 result=real(*args,**kw);sources.clear();sources.update({sha((args[2]['video_sha256']+':'+t['key']).encode()):t for t in result});return result
transfer.replay=audited

def overlap(a,b):
 area=lambda b:(b[2]-b[0])*(b[3]-b[1]);inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));return inter/max(1,area(a),area(b))

def check(f):
 packet=json.loads(f.read_text());cid=int(f.stem.rsplit('-',2)[-2]);T=P/'validation'/f.stem;T.mkdir();D=T/'catalog.sqlite';shutil.copy2(P/'references.sqlite',D)
 with closing(sqlite3.connect(D))as c,c:
  c.execute('PRAGMA foreign_keys=ON');c.execute('DELETE FROM pc_helper_leases');c.execute('DELETE FROM identity_analysis_jobs')
  for n in('identity_samples','subject_type_samples'):c.execute('DELETE FROM '+n+' WHERE detection_id IN(SELECT detection_id FROM clip_detections WHERE catalog_id=?)',(cid,))
  for n in('clip_detections','clip_reviews','clip_unknown_motion'):c.execute('DELETE FROM '+n+' WHERE catalog_id=?',(cid,))
  c.execute('UPDATE clips SET filename=?,video_path=?,local_present=1 WHERE id=?',(str(cid)+'.mp4',str(cid)+'.mp4',cid));c.execute("INSERT INTO identity_analysis_jobs(catalog_id,state,message)VALUES(?,'queued','Private sustained inference check')",(cid,))
 zones=json.loads((P/'inputs'/f'{cid}-manifest.json').read_text())['zones'];q=Coordinator(D,P/'archive',cfg['contract'],lambda _:zones,lambda:True,transfer_root=T,max_slots=3);m=q.claim('offline-sustained-copy',cfg['contract'],ttl=1800);assert m and m['catalog_id']==cid;m=q.export(m['token'],T/'outgoing'/m['token']);assert packet['video_sha256']==m['video_sha256'];packet.update(token=m['token'],manifest_sha256=sha(canonical(m)));start=time.monotonic();receipt=q.commit(canonical(packet));assert receipt['status']=='accepted';assert q.commit(canonical(packet))['duplicate'];seconds=time.monotonic()-start
 (T/'sources.json').write_text(json.dumps([{k:t.get(k)for k in('key','subject_type','crop_seconds','review_crop_box','_review_link_keys')}for t in sources.values()],indent=2));rows=get_clip_identities(D,cid)
 with sqlite3.connect(D)as c:keys=dict(c.execute('SELECT detection_id,detection_key FROM identity_evidence WHERE catalog_id=?',(cid,)))
 native={t['key']:sha(t['crop_jpeg'])for t in validate_evidence(packet['route_evidence'])};expected={'light_dog','dark_dog','black_white_cat'}if cid==40019 else {'Bella'}if cid==39291 else {'Jiminy','Kushka','Lola'};mapped={};animal={a:[]for a in expected};person=[]
 for r in rows:
  t=sources[keys[r['detection_id']]];actor=None
  if cid==40019:actor=actors_main['source_keys'].get(t['key'])
  else:
   hits={g['actor']for g in gold[str(cid)]if overlap(t['review_crop_box'],g['box'])>=.5}
   if len(hits)==1:actor=next(iter(hits))
  assert actor in expected|{'person'},('Unannotated/background source',cid,t['key'],t['review_crop_box']);mapped[r['detection_id']]=actor
  if actor=='person':assert r['subject_type']=='Person'and not r['confirmed'];person.append(r);continue
  animal[actor].append(r);kind='Dog'if'dog'in actor else'Cat';assert r['subject_type']==kind and not r['confirmed'],('Wrong type/prior confirmation',actor,r['subject_type'])
 if cid==40019:
  assert set(actors_main['native_actors'])<={t['key']for t in sources.values()}
  with sqlite3.connect(D)as c:
   for did,key in keys.items():
    t=sources[key]
    if t['key']in native:assert sha(c.execute('SELECT crop_jpeg FROM identity_evidence WHERE detection_id=?',(did,)).fetchone()[0])==native[t['key']]
 actions=[]
 for actor,rr in animal.items():
  assert rr,('Missed animal',actor);paths={r.get('path_key')or str(r['detection_id'])for r in rr};assert len(paths)==1,('Split path',actor,paths);path=rr[0].get('path_key');members={r['detection_id']for r in rr};assert members=={r['detection_id']for r in rows if (r.get('path_key')or str(r['detection_id']))==next(iter(paths))},('Mixed path',actor)
  with closing(sqlite3.connect(D))as c:
   c.row_factory=sqlite3.Row;before={r['detection_id']:dict(r)for r in c.execute('SELECT *FROM clip_detections')};images={r[0]:sha(r[1])for r in c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence')}
  kind='Dog'if'dog'in actor else'Cat'
  with patch.object(identity_analysis,'prepare_detections',side_effect=AssertionError('Rescoring after acceptance'))as score:
   afterrows=assign_identity(D,cid,None,kind,detection_id=rr[0]['detection_id'],path_key=path);assert score.call_count==0
  assert all(r['confirmed']and r['subject_type']==kind for r in afterrows if r['detection_id']in members)
  with closing(sqlite3.connect(D))as c:
   c.row_factory=sqlite3.Row;after={r['detection_id']:dict(r)for r in c.execute('SELECT *FROM clip_detections')};assert all(after[k]==v for k,v in before.items()if k not in members);assert images=={r[0]:sha(r[1])for r in c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence')}
  actions.append(dict(actor=actor,kind=kind,crops=len(members),confirmations=1,other_paths_unchanged=True,jpegs_unchanged=True,rescoring=0))
 with sqlite3.connect(D)as c:assert bool(c.execute('SELECT 1 FROM clip_reviews WHERE catalog_id=?',(cid,)).fetchone())==(not bool(person))
 return dict(passed=True,name=f.stem,catalog_id=cid,commit_seconds=seconds,paths=len(actions),animal_crops=sum(a['crops']for a in actions),confirmations=len(actions),person_crops=len(person),actions=actions,live_writes=0)

for _ in range(1800):
 pending=[f for f in sorted((P/'inbox').glob('*.json'))if not(P/'evidence'/(f.stem+'.json')).exists()]
 for f in pending:
  try:r=check(f)
  except Exception as e:r=dict(passed=False,name=f.stem,error=repr(e),traceback=traceback.format_exc())
  (P/'evidence'/(f.stem+'.json')).write_text(json.dumps(r,indent=2));print(json.dumps({k:v for k,v in r.items()if k not in('actions','traceback')}),flush=True)
 if(P/'uploads.complete').exists()and not pending:break
 time.sleep(2)


