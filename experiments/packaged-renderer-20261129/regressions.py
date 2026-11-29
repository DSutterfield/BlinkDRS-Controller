from pathlib import Path
import sys,json,unittest,tempfile
P=Path(__file__).resolve().parent;F=P.parent/'renderer-full-20261129';R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');cfg=json.loads((P/'helper-config.json').read_text());sys.path[:0]=[str(P/'source'),str(R/'tests'),str(F),*cfg['libraries']];tempfile.tempdir=str(P/'runtime-temp')
import torch
torch.set_num_threads(2);torch.set_num_interop_threads(1)
names=['test_route_reentry','test_cat_vectors','test_animal_vector_links','test_route_seed_budget_updated','test_subject_type_busy','test_route_uncertainty','test_route_bridge_frontiers','test_route_clear_type','test_route_fragment_species','test_animal_type_temporal','test_analysis_failure_guards','test_animal_review_routes','test_pc_route_transfer','test_route_type_evidence','test_scalar_preprocess','test_ssd_batch_cost','test_ssd_contiguous','test_pet_feature_cache','test_native_endpoint_species','test_portable_source.SharedSourceValidationTests','test_endpoint_cache','test_replay_presence_cache.PresenceMemoTests','test_planned_renderer','test_renderer_capabilities']
r=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromNames(names));(P/'evidence/regressions.json').write_text(json.dumps(dict(passed=r.wasSuccessful(),tests=r.testsRun,failures=len(r.failures),errors=len(r.errors)),indent=2));assert r.wasSuccessful()
