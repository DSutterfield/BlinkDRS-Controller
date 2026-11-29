from pathlib import Path
import sys,unittest,json,importlib.util,tempfile
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');sys.path[:0]=[str(P/'candidate'),str(R/'tests'),str(P),*json.loads((P/'config.json').read_text())['libraries']]
tempfile.tempdir=str(P/'temp')
import torch
torch.set_num_threads(2);torch.set_num_interop_threads(1)
names=['test_route_reentry','test_cat_vectors','test_animal_vector_links','test_route_seed_budget_updated','test_subject_type_busy','test_route_uncertainty','test_route_bridge_frontiers','test_route_clear_type','test_route_fragment_species','test_animal_type_temporal','test_analysis_failure_guards','test_animal_review_routes','test_pc_route_transfer','test_route_type_evidence','test_scalar_preprocess','test_ssd_batch_cost','test_ssd_contiguous','test_pet_feature_cache','test_native_endpoint_species','test_portable_source.SharedSourceValidationTests','test_endpoint_cache','test_replay_presence_cache.PresenceMemoTests','test_planned_renderer','test_renderer_capabilities'];suite=unittest.defaultTestLoader.loadTestsFromNames(names);result=unittest.TextTestRunner(verbosity=1).run(suite);(P/'evidence/full-regressions.json').write_text(json.dumps(dict(passed=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors)),indent=2));assert result.wasSuccessful()
# Explicit empty-anchor and tied-order cases for the exact greedy update.
from animal_review_routes import bounded_supplemental_seeds
rows=[dict(frame=i,box=[0,0,20,20],confidence=.8)for i in(0,15,30)]
assert bounded_supplemental_seeds(rows,[],30,2)==[rows[0],rows[2]]
print('Empty-anchor selection remains deterministic')

