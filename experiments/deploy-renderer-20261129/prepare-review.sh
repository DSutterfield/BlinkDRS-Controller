set -eu
python3 -B - <<'PY'
from pathlib import Path
import shutil,sqlite3,json,hashlib
P=Path('/home/dan/BlinkDRS-offline/deploy-renderer-20261129').resolve()/'postreview';O=Path('/home/dan/BlinkDVR/.deployment-checks/packaged-renderer-20261129');P.mkdir();(P/'source').symlink_to('/home/dan/BlinkDRS-Controller',target_is_directory=True);(P/'fixture').mkdir();(P/'fixture/archive').symlink_to(O/'fixture/archive',target_is_directory=True);(P/'thumbs').symlink_to(O/'thumbs',target_is_directory=True);(P/'evidence').mkdir();(P/'fixtures').mkdir()
for n in ('review-plan.json','quality.json'):shutil.copy2(O/'evidence'/n,P/'evidence'/n)
for n in ('cases.json','api.py'):shutil.copy2(O/n,P/n)
for case in json.loads((P/'cases.json').read_text()):
 cid=case['catalog_id'];T=P/'fixtures'/str(cid);T.mkdir();D=T/'catalog.sqlite'
 with sqlite3.connect('file:'+str(O/'fixtures'/str(cid)/'catalog.sqlite')+'?mode=ro',uri=True)as a,sqlite3.connect(D)as b:a.backup(b)
 with sqlite3.connect(D)as c:c.execute('UPDATE clip_detections SET confirmed=0,identity_id=NULL');c.execute('DELETE FROM clip_reviews');assert c.execute('PRAGMA quick_check').fetchone()[0]=='ok'
print('Six deployed-source review copies prepared; real reviews unchanged')
PY
