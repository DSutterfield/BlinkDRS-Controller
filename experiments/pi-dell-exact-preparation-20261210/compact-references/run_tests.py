from pathlib import Path
import sys,os,tempfile,json,unittest
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');cfg=json.loads(Path('C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper/config.json').read_text(encoding='utf-8-sig'))
sys.path[:0]=[str(P/'candidate'),str(P),str(R/'tests'),str(R),*cfg['libraries']];(P/'test-temp').mkdir(exist_ok=True);tempfile.tempdir=str(P/'test-temp');os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',BLINK_BOUNDED_TYPE_EXPORT='1')
suite=unittest.defaultTestLoader.loadTestsFromNames(['test_bounded_reference_export','test_reference_snapshot_guard','test_pc_helper_scoring_fences'])
r=unittest.TextTestRunner(verbosity=2).run(suite);sys.exit(0 if r.wasSuccessful()else 1)
