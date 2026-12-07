/home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B - <<'PY'
from pathlib import Path
import sys,os,unittest,json
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-memory-20261202');sys.path[:0]=[str(p/'source'),str(p)]
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
import test_association_scope
results=[]
for cache in('0','64'):
 os.environ['BLINK_ROUTE_FRAME_CACHE_MB']=cache
 suite=unittest.defaultTestLoader.loadTestsFromModule(test_association_scope)
 result=unittest.TextTestRunner(verbosity=1).run(suite)
 results.append(dict(cache_mb=int(cache),tests=result.testsRun,passed=result.wasSuccessful()))
out=dict(passed=all(v['passed']for v in results),cases=results,thread_restore_and_budget_forwarding=True)
(p/'association-scope-regression.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
assert out['passed']
PY
