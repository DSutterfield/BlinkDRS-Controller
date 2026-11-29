set -eu
python3 -B - <<'PY'
exec(open('/home/dan/BlinkDRS-offline/deploy-lola-20261129/deploy-common.py').read())
from datetime import datetime
from urllib.request import Request
cut=json.loads((P/'evidence/pi-deployed.json').read_text())['utc']
with closing(sqlite3.connect(D.as_uri()+'?mode=ro',uri=True))as c:
 c.row_factory=sqlite3.Row;rows=[dict(r)for r in c.execute('SELECT c.*,n.clip_number FROM clips c JOIN clip_numbers n ON n.catalog_id=c.id WHERE c.local_present=1 ORDER BY c.id DESC LIMIT 30')]
 candidates=[r for r in rows if r['captured_at']and datetime.fromisoformat(r['captured_at']).timestamp()>cut]
 if not candidates:print(json.dumps(dict(waiting=True,latest_clip=rows[0]['clip_number'],latest_capture=rows[0]['captured_at'],cloud_poll=get('health')['last_poll_success_at'])));raise SystemExit(0)
 row=candidates[0];before=bool(c.execute('SELECT 1 FROM clip_reviews WHERE catalog_id=?',(row['id'],)).fetchone())
 f=(Path('/home/dan/BlinkDVR')/row['video_path']).resolve();assert f.is_relative_to(Path('/home/dan/BlinkDVR'))and f.is_file()and f.stat().st_size==row['file_size_bytes']
 req=Request('http://127.0.0.1:8000/api/v1/clips/'+row['filename']+'/video',headers={'Range':'bytes=0-65535'})
 with urlopen(req,timeout=40)as response:body=response.read();assert response.status==206 and b'ftyp'in body[:32]
 after=bool(c.execute('SELECT 1 FROM clip_reviews WHERE catalog_id=?',(row['id'],)).fetchone());assert before==after
 out=dict(passed=True,clip_number=row['clip_number'],catalog_id=row['id'],camera=row['device_name_snapshot'],captured_at=row['captured_at'],after_cutover=True,bytes=f.stat().st_size,range_playback_passed=True,review_flag_unchanged=True,analysis=get('clips/catalog/'+str(row['id'])+'/analysis'),utc=time.time())
 (P/'evidence/new-recording.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
