from pathlib import Path
import sys,os,tempfile,unittest,json
P=Path('/home/dan/BlinkDVR/.deployment-checks/frame-cache-pilot-20261209');R=Path('/home/dan/BlinkDRS-Controller');(P/'test-temp').mkdir(exist_ok=True);tempfile.tempdir=str(P/'test-temp');sys.path[:0]=[str(P/'candidate'),str(P/'tests'),str(R)];os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',BLINK_SOURCE_FFMPEG=str(R/'source-renderer/ffmpeg'))
(P/'qualification-candidate-hashes.json').write_bytes((P/'candidate-hashes.json').read_bytes())
os.environ['PYTHONPATH']=str(P/'candidate')+':'+str(R)
names=['test_validation_frame_cache','test_route_stage_budget','test_route_motion_store','test_association_budget','test_association_scope','test_pc_route_transfer','test_animal_review_routes','test_route_source_crops','test_source_frame_health','test_pc_helper_scoring_fences'];r=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromNames(names));(P/'pi-unit-result.json').write_text(json.dumps(dict(tests=r.testsRun,success=r.wasSuccessful(),failures=len(r.failures),errors=len(r.errors))));print('TOTAL',r.testsRun,'SUCCESS',r.wasSuccessful());sys.exit(0 if r.wasSuccessful()else 1)
