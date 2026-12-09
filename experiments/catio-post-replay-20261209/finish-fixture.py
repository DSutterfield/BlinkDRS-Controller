from pathlib import Path
import json,hashlib,sqlite3,shutil,sys
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');R=Path('/home/dan/BlinkDRS-Controller');sys.path.insert(0,str(R));assert json.loads((P/'snapshot-result.json').read_text())['reference_guard_exact'];m=json.loads((P/'manifest.json').read_text());db=P/'scoring.sqlite'
from pc_helper_snapshot import export_references
from pc_helper_inputs import reference_context,clip_context,validate_reference_guard
export_references(str(db),P/'references.sqlite',42669,m['context_sha256'],expected_clip_context=m['clip_context_sha256'])
with sqlite3.connect(P/'references.sqlite')as c:
 c.row_factory=sqlite3.Row;assert reference_context(c,42669)==m['reference_context_sha256']and clip_context(c,42669)==m['clip_context_sha256']and validate_reference_guard(c,42669,m['reference_guard'])
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True)as c:path=c.execute('SELECT video_path FROM clips WHERE id=42669').fetchone()[0]
source=(Path('/home/dan/BlinkDVR')/path).resolve();assert source.is_relative_to('/home/dan/BlinkDVR');assert not(P/'video.mp4').exists();shutil.copyfile(source,P/'video.mp4');assert hashlib.sha256((P/'video.mp4').read_bytes()).hexdigest()==m['video_sha256'];(P/'packet-sha.json').write_text(json.dumps(dict(sha256=hashlib.sha256((P/'pending-result.json').read_bytes()).hexdigest())));print('Private replay and full-gallery scoring fixture ready; live data unchanged')
