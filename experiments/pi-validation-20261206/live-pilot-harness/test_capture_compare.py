"""Private same-input recognition audit of a live pilot sample1.0.0,2026-12-06."""
from pathlib import Path
import os,sys,json,sqlite3,shutil,time,traceback
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-live-opt-20261206/capture-full-fixture');token,arm=sys.argv[1:];assert len(token)==32 and arm in('baseline','candidate','reference')
s=P/'samples'/token;outdir=s/('audit-'+arm);outdir.mkdir(exist_ok=False);out=dict(token=token,arm=arm,passed=False);start=time.time()
try:
 meta=json.loads((s/'sample.json').read_text());os.environ.update(meta['environment']);(outdir/'frames').mkdir();os.environ.update(BLINK_ROUTE_FRAME_SPOOL_DIR=str(outdir/'frames'),BLINK_PI_REPLAY_FRAME_CACHE='1'if arm=='candidate'else'0',BLINK_ROUTE_MOTION_CACHE_MB='64'if arm=='baseline'else'512',BLINK_ROUTE_LAZY_MOTION_SPILL='1'if arm=='candidate'else'0')
 source=P/arm if arm!='reference'else P.parent/'pi-opt-20261206-v4/reference-source';sys.path[:0]=[str(source),str(P/'launcher')]
 from pc_helper_wire import decode,canonical,encode_rows
 from pilot_capture import freeze,save
 from pilot_review import review
 from pc_helper_route_transfer import replay
 from identity_analysis import prepare_detections,publish_prepared
 packet,obs=decode((s/'packet.json').read_bytes());manifest=json.loads((s/'manifest.json').read_text());db=outdir/'catalog.sqlite';shutil.copyfile(s/'catalog.sqlite',db)
 replayed=replay(packet,obs,manifest,s/'video.mp4',s/'references.sqlite',identity_db=db);encoded=canonical(encode_rows(replayed,True));(outdir/'replayed.json').write_bytes(encoded)
 out['replayed_live_exact']=encoded==(s/'live-replayed.json').read_bytes()
 with sqlite3.connect(db,timeout=3)as c:
  c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');prepared=prepare_detections(c,meta['catalog_id'],replayed,fingerprint=manifest['video_sha256'])
  publish_prepared(c,meta['catalog_id'],manifest['video_sha256'],replayed,prepared)
  rows=[dict(r)for r in c.execute('SELECT d.subject_type,d.identity_id,d.confirmed,d.confidence,d.first_seen_seconds,d.last_seen_seconds,e.detection_key,e.crop_jpeg,e.embedding,e.embedding_model,e.quality_score FROM clip_detections d LEFT JOIN identity_evidence e USING(detection_id)WHERE d.catalog_id=?ORDER BY e.detection_key,d.detection_id',(meta['catalog_id'],))]
 save(outdir/'review-state.json',review(db,meta['catalog_id']));out['review_live_exact']=(outdir/'review-state.json').read_bytes()==(s/'live-review-state.json').read_bytes()
 save(outdir/'published.json',rows);out['published_live_exact']=(outdir/'published.json').read_bytes()==(s/'live-published.json').read_bytes()
 out['passed']=all(out[k]for k in('replayed_live_exact','review_live_exact','published_live_exact'))
except BaseException:out['error']=traceback.format_exc()
out['seconds']=time.time()-start;(outdir/'result.json').write_text(json.dumps(out,indent=2));print(json.dumps(out),flush=True)
if not out['passed']:raise SystemExit(1)
