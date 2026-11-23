import ast,inspect,os,unittest
from types import SimpleNamespace
from unittest.mock import patch,Mock
import animal_route_runtime as runtime

class NativeAssociationBudget(unittest.TestCase):
    def exercise(self,moving=False):
        rows=[];base=SimpleNamespace(pet_version='pinned');scene=SimpleNamespace(models=base,cv2=object())
        presence=Mock();presence.evidence={}
        answers=[([],dict(moving_gap_search=['gap'])),([], {})]if moving else[([], {})]
        with patch.dict(os.environ,{'BLINK_ANIMAL_REVIEW_ROUTES':'1'},clear=True),\
             patch('native_species_evidence.finalize_types',return_value=(rows,{})),\
             patch.object(runtime,'presence_reader',return_value=presence),\
             patch.object(runtime,'collect',return_value=({'proposals':[]},{})),\
             patch.object(runtime,'collect_native_bridge',return_value={}),\
             patch.object(runtime,'collect_occlusion_bridge',return_value={}),\
             patch.object(runtime,'collect_moving_gap',return_value={'observations':1}),\
             patch('animal_review_routes.recover',side_effect=answers)as recover:
            self.assertEqual(runtime.run('fixture.mp4',rows,scene),[])
        return recover.call_args_list
    def test_native_association_gets_supported_longer_allowance(self):
        calls=self.exercise();self.assertEqual(len(calls),1);self.assertEqual(calls[0].kwargs,{'budget':240})
    def test_optional_gap_retry_gets_same_allowance(self):
        calls=self.exercise(True);self.assertEqual(len(calls),2)
        self.assertTrue(all(call.kwargs=={'budget':240}for call in calls))
    def test_all_association_calls_use_explicit_allowance(self):
        calls=[n for n in ast.walk(ast.parse(inspect.getsource(runtime.run)))if isinstance(n,ast.Call)and isinstance(n.func,ast.Name)and n.func.id=='recover']
        self.assertEqual(len(calls),2)
        self.assertTrue(all(len(n.args)==6 and [(k.arg,k.value.value)for k in n.keywords]==[('budget',240)]for n in calls))

if __name__=='__main__':unittest.main()
