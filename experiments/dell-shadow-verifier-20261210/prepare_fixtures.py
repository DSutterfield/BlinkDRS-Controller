"""Shadow fixture1.1.0: derive only isolated copies; preserve every human/catalog record live."""
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import json,sqlite3,zipfile,hashlib,sys,shutil,time,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');R=Path('/home/dan/BlinkDRS-Controller');sys.path.insert(0,str(R));os.environ['BLINK_BOUNDED_TYPE_EXPORT']='1'
from pc_helper_wire import canonical,sha,decode
from pc_helper_inputs import publication_context,clip_context,reference_context,validate_reference_guard
from pc_helper_snapshot import export_references
last=0;started=time.time()
def health():
 global last
 if time.time()-started>600:raise TimeoutError('Private fixture preparation deadline')
 if time.time()-last<3:return
 last=time.time()
 for ep in('health','liveview/status','liveview/recording'):
  t=time.monotonic()
  with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as response:v=json.load(response)
  assert time.monotonic()-t<1.5 and(ep!='health'or v['status']=='ok'),'Controller response guard'
  assert not(ep=='liveview/status'and v['active'])and not(ep=='liveview/recording'and v['state']not in('idle','saved')),'Live View/recording priority'
assert json.loads((P/'snapshot-result.json').read_text())['passed'];health()
seeds=P/'seeds';seeds.mkdir(exist_ok=False)
with zipfile.ZipFile(P/'seeds-private.zip')as z:
 for name in z.namelist():assert not Path(name).is_absolute()and'..'not in Path(name).parts
 z.extractall(seeds)
selection=json.loads((seeds/'selection.json').read_text());meta={r['catalog_id']:r for r in selection['candidates']};valid=[];skipped=[];guard_cache={}
with closing(sqlite3.connect(P/'scoring.sqlite'))as c,closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2))as live:
 c.row_factory=live.row_factory=sqlite3.Row;c.set_progress_handler(lambda:(health()or 0),50000);common=None
 for cid in meta:
  health();root=seeds/str(cid);m=json.loads((root/'manifest.json').read_text());raw=(root/'pending-result.json').read_bytes();packet,obs=decode(raw)
  reason=None
  if packet['manifest_sha256']!=sha(canonical(m))or packet['video_sha256']!=m['video_sha256']:reason='packet_binding'
  elif c.execute('SELECT count(*)FROM clip_detections WHERE catalog_id=?AND confirmed=1',(cid,)).fetchone()[0]:reason='human_edited_own_clip'
  elif c.execute('SELECT count(*)FROM identity_samples s JOIN clip_detections d USING(detection_id)WHERE d.catalog_id=?',(cid,)).fetchone()[0]:reason='own_gallery_sample'
  elif c.execute('SELECT 1 FROM evaluation_excluded_clips WHERE catalog_id=?',(cid,)).fetchone():reason='held_out'
  elif clip_context(c,cid)!=m['clip_context_sha256']:reason='changed_clip_context'
  if reason is None:
   if common is None:common=reference_context(c,cid)
   # Own confirmed references are absent above, so all candidates share this
   # frozen current capped pool. Older/different pools are not silently widened.
   if common!=m['reference_context_sha256']:reason='different_reference_pool'
   else:
    key=sha(canonical(m['reference_guard']))
    if key not in guard_cache:guard_cache[key]=validate_reference_guard(c,cid,m['reference_guard'])
    if not guard_cache[key]:reason='changed_reference_guard'
  accepted=live.execute("SELECT result_sha256 FROM pc_helper_leases WHERE catalog_id=?AND status='accepted'AND result_sha256=?",(cid,sha(raw))).fetchone()
  if accepted is None:reason='native_acceptance_not_found'
  if reason:skipped.append(dict(catalog_id=cid,reason=reason));continue
  clip=c.execute('SELECT c.video_path,c.device_id,d.name FROM clips c LEFT JOIN devices d ON d.id=c.device_id WHERE c.id=?',(cid,)).fetchone();valid.append(dict(meta[cid],camera=clip['name'],video_path=clip['video_path'],device_id=clip['device_id']))
 selected=[]
 # The proposed set already covers five cameras and edge/empty/mixed cases.
 for cid in selection['primary']:
  row=next((r for r in valid if r['catalog_id']==cid),None)
  if row:selected.append(row)
 for row in valid:
  if len(selected)>=12:break
  if row not in selected:selected.append(row)
 assert len(selected)==12,dict(valid=len(valid),skipped=skipped)
 assert len({r['device_id']for r in selected})>=4,'Insufficient camera coverage'
 before=publication_context(c);c.execute('PRAGMA foreign_keys=ON')
 for row in selected:c.execute('DELETE FROM clip_detections WHERE catalog_id=?AND confirmed=0',(row['catalog_id'],))
 c.commit();assert publication_context(c)==before
 c.execute('PRAGMA wal_checkpoint(TRUNCATE)');c.commit()
fixture=P/'fixture';fixture.mkdir(exist_ok=False)
# Rename only the completed, private snapshot. The live catalog is never a target.
os.replace(P/'scoring.sqlite',fixture/'scoring.sqlite')
cases=[]
for row in selected:
 health();cid=row['catalog_id'];dest=fixture/str(cid);dest.mkdir();root=seeds/str(cid)
 for n in('manifest.json','pending-result.json','receipt.json'):shutil.copyfile(root/n,dest/n)
 m=json.loads((dest/'manifest.json').read_text());video=(Path('/home/dan/BlinkDVR')/row['video_path']).resolve();assert video.is_relative_to('/home/dan/BlinkDVR')and video.is_file();shutil.copyfile(video,dest/'video.mp4');assert sha((dest/'video.mp4').read_bytes())==m['video_sha256']
 export_references(str(fixture/'scoring.sqlite'),dest/'references.sqlite',cid,m['context_sha256'],expected_clip_context=m['clip_context_sha256'])
 with closing(sqlite3.connect(dest/'references.sqlite'))as refs:
  refs.row_factory=sqlite3.Row;assert reference_context(refs,cid)==m['reference_context_sha256']and validate_reference_guard(refs,cid,m['reference_guard'])
 cases.append({k:row[k]for k in('catalog_id','camera','device_id','duration','types','observations','detail_rows','route_native')});(P/'fixture-progress.json').write_text(json.dumps(dict(cases=cases,utc=time.time()),indent=2))
def file_sha(path):
 h=hashlib.sha256()
 with path.open('rb')as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
pins={str(p.relative_to(fixture)):file_sha(p)for p in fixture.rglob('*')if p.is_file()}
(P/'cases.json').write_text(json.dumps(cases,indent=2));(P/'fixture-hashes.json').write_text(json.dumps(pins,indent=2));(P/'fixtures-ready.json').write_text(json.dumps(dict(passed=True,cases=len(cases),cameras=len({c['device_id']for c in cases}),skipped=skipped,publication_context=before,utc=time.time()),indent=2));print(json.dumps(dict(passed=True,cases=cases,skipped=skipped)),flush=True)
