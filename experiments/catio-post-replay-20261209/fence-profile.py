from pathlib import Path
import json,time,sqlite3,hashlib,sys,cProfile,pstats,io
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');sys.path.insert(0,'/home/dan/BlinkDRS-Controller');from pc_helper_inputs import publication_context,validate_reference_guard,reference_context,clip_context
m=json.loads((P/'manifest.json').read_text());out={'started_utc':time.time(),'counts':{},'timings':{}};db=Path('/home/dan/BlinkDVR/blink_catalog.db');out['catalog_bytes']=db.stat().st_size
with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=2)as c:
 c.row_factory=sqlite3.Row
 for n in ['identity_samples','identities','clip_detections','subject_type_samples']:
  t=time.monotonic();out['counts'][n]=c.execute('SELECT count(*)FROM '+n).fetchone()[0];out['timings']['count:'+n]=time.monotonic()-t
 for name,fn in [('pinned_guard',lambda:validate_reference_guard(c,42669,m['reference_guard'])),('reference_context',lambda:reference_context(c,42669)),('own_clip_context',lambda:clip_context(c,42669))]:
  t=time.monotonic();out[name]=fn();out['timings'][name]=time.monotonic()-t
 (P/'fence-progress.json').write_text(json.dumps(out,indent=2));prof=cProfile.Profile();t=time.monotonic();prof.enable();out['publication_context']=publication_context(c);prof.disable();out['timings']['publication_context']=time.monotonic()-t;prof.dump_stats(str(P/'fence-profile.pstats'));s=io.StringIO();pstats.Stats(prof,stream=s).sort_stats('cumulative').print_stats(35);(P/'fence-profile.txt').write_text(s.getvalue())
out['finished_utc']=time.time();(P/'fence-result.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
