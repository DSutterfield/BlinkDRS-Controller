"""Private reference-export resource probe1.0.0,2026-12-10; no live writes."""
from pathlib import Path
import sys,json,time,sqlite3,hashlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-doorway-20261210');OLD=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');R=Path('/home/dan/BlinkDRS-Controller');sys.path.insert(0,str(R));from pc_helper_snapshot import export_references
from pc_helper_inputs import context_parts,reference_context,clip_context,reference_guard,validate_reference_guard
start=time.monotonic();db=OLD/'scoring.sqlite';target=P/'private-export.sqlite';assert not target.exists()
with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)as c:c.row_factory=sqlite3.Row;parts=context_parts(c,42669);guard=reference_guard(c,42669)
export_references(db,target,42669,parts['context_sha256'],expected_clip_context=parts['clip_context_sha256'])
with sqlite3.connect(target.as_uri()+'?mode=ro',uri=True)as c:c.row_factory=sqlite3.Row;assert reference_context(c,42669)==parts['reference_context_sha256']and clip_context(c,42669)==parts['clip_context_sha256']and validate_reference_guard(c,42669,guard)
h=hashlib.sha256()
with target.open('rb')as f:
 for b in iter(lambda:f.read(1048576),b''):h.update(b)
(P/'export-result.json').write_text(json.dumps(dict(passed=True,seconds=time.monotonic()-start,bytes=target.stat().st_size,sha256=h.hexdigest(),native_reference_guards_exact=True,live_catalog_opened=False,live_claims=0,live_publication=0),indent=2));print('Private source export and native guards passed')
