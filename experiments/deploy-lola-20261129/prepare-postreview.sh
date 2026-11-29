set -eu
python3 -B - <<'PY'
from pathlib import Path
import shutil,sqlite3,json,hashlib
P=Path('/home/dan/BlinkDRS-offline/deploy-lola-20261129').resolve()/'postreview';O=Path('/home/dan/BlinkDVR/.deployment-checks/packaged-lola-20261129')
P.mkdir();(P/'source').symlink_to('/home/dan/BlinkDRS-Controller',target_is_directory=True);(P/'fixture').mkdir();(P/'fixture/archive').symlink_to(O/'fixture/archive',target_is_directory=True);(P/'thumbs').symlink_to(O/'thumbs',target_is_directory=True);(P/'evidence').mkdir();(P/'fixtures').mkdir()
for n in('review-plan.json','quality.json'):shutil.copy2(O/'evidence'/n,P/'evidence'/n)
for n in('cases.json','api.py'):shutil.copy2(O/n,P/n)
for case in json.loads((P/'cases.json').read_text()):
 cid=case['catalog_id'];T=P/'fixtures'/str(cid);T.mkdir();D=T/'catalog.sqlite'
 with sqlite3.connect((O/'fixtures'/str(cid)/'catalog.sqlite').as_uri()+'?mode=ro',uri=True)as a,sqlite3.connect(D)as b:a.backup(b)
 with sqlite3.connect(D)as c:
  for n in('identity_samples','subject_type_samples'):c.execute('DELETE FROM '+n+' WHERE detection_id IN(SELECT detection_id FROM clip_detections WHERE catalog_id=?)',(cid,))
  c.execute('UPDATE clip_detections SET confirmed=0,identity_id=NULL');c.execute('DELETE FROM clip_reviews');assert c.execute('PRAGMA quick_check').fetchone()[0]=='ok'
print('Seven deployed-handler review copies prepared; live catalog and profiles unchanged')
PY
export XDG_RUNTIME_DIR=/run/user/1000
systemd-run --user --unit=blink-deployed-lola-20261129-review --collect -p Nice=19 /bin/bash -c '/home/dan/BlinkDRS-Controller/.venv/bin/python -B /home/dan/BlinkDVR/.deployment-checks/deploy-lola-20261129/postreview/api.py > /home/dan/BlinkDVR/.deployment-checks/deploy-lola-20261129/postreview/api.log 2>&1'
