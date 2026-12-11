from pathlib import Path
import sys,json,os,tempfile,unittest,importlib.util
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller')if os.name=='nt'else Path('/home/dan/BlinkDRS-Controller')
if os.name=='nt':
 cfg=json.loads((Path('C:/Users/DanSu/AppData/Local')/'BlinkDRS/PCHelper/config.json').read_text());sys.path[:0]=cfg['libraries']
sys.path[:0]=[str(P/'candidate'),str(R),str(P)];(P/'test-temp').mkdir(exist_ok=True);tempfile.tempdir=str(P/'test-temp');os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',BLINK_ROUTE_VALIDATION_CACHE_ENCODING='raw')
suite=unittest.TestSuite()
for name,path in [('existing_cache',P/'existing_cache_tests.py'),('new_exact',P/'test_exact_preparation.py'),('delta_exact',P/'test_exact_delta.py'),('fresh_refs',P/'test_reference_freshness.py')]:
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(m))
result=unittest.TextTestRunner(verbosity=1).run(suite);sys.exit(0 if result.wasSuccessful()else 2)
