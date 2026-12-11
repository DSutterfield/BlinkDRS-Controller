from pathlib import Path
import sys,os,tempfile,unittest,json,hashlib,sqlite3
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');R=Path('/home/dan/BlinkDRS-Controller');sys.path[:0]=[str(P/'candidate'),str(P),str(P/'tests'),str(R)];sys.path.append(str(R/'.venv/lib/python3.13/site-packages'));os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',BLINK_BOUNDED_TYPE_EXPORT='1');tempfile.tempdir=str(P/'temp');Path(tempfile.tempdir).mkdir(exist_ok=True)
r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(['test_bounded_reference_export','test_reference_snapshot_guard','test_pc_helper_scoring_fences','test_transfer_retention']))
assert r.wasSuccessful()
from subject_type_learning import load_references
from pc_helper_inputs import reference_context,clip_context,validate_reference_guard
def digest(rows):
 h=hashlib.sha256()
 for row in rows:h.update(json.dumps(dict(row),sort_keys=True,separators=(',',':')).encode())
 return h.hexdigest()
checks=[]
for cid in(43027,43028):
 m=json.loads((Path('/home/dan/BlinkDVR/.deployment-checks/pi-validation-queue-20261210')/str(cid)/'manifest.json').read_text());packet=json.loads((Path('/home/dan/BlinkDVR/.deployment-checks/pi-validation-queue-20261210')/str(cid)/'pending-result.json').read_text());model=packet['route_evidence']['model'];values=[]
 for mode in('baseline','bounded'):
  path=P/(mode+'-'+str(cid)+'.sqlite');pool=load_references(path,model,cid) # actual client read/write schema initialization
  with sqlite3.connect(path)as c:
   c.row_factory=sqlite3.Row;assert reference_context(c,cid)==m['reference_context_sha256']and clip_context(c,cid)==m['clip_context_sha256']and validate_reference_guard(c,cid,m['reference_guard'])
  values.append((digest(pool),digest(pool.support_rows)))
 assert values[0]==values[1];checks.append(dict(catalog_id=cid,default_client_initialization_exact=True))
(P/'qualification.json').write_text(json.dumps(dict(passed=True,tests=r.testsRun,read_write_client_checks=checks),indent=2));print('Native regression and default client initialization PASSED')
