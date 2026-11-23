import os,unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from person_animal_correction import corroborated_parts,correct
from test_person_animal_parts import ranks

def proposal(engine,kind='Dog',score=.45,box=None,**kw):
    return dict(subject_type=kind,source_subject_type=kind,source_detector_model=engine+':pinned',
                confidence=score,box=box or [110,110,290,250],**kw)

class PresenceConsensus(unittest.TestCase):
    def pair(self):return [proposal('ssdlite-coco'),proposal('yolo11s-cat-onnx-v1','Cat',.54)]
    def test_independent_engines_can_agree_on_presence_despite_species_disagreement(self):
        self.assertTrue(corroborated_parts(self.pair(),[100,100,300,500]))
    def test_two_windows_from_same_engine_are_one_vote(self):
        self.assertFalse(corroborated_parts([proposal('ssdlite-coco')]*2,[100,100,300,500]))
    def test_corrected_person_is_not_an_animal_detector_vote(self):
        p=self.pair();p[0]['source_subject_type']='Person';self.assertFalse(corroborated_parts(p,[100,100,300,500]))
    def test_other_animal_body_location_cannot_supply_cat_dog_presence(self):
        p=self.pair();p[0]['body_location_only']=True;self.assertFalse(corroborated_parts(p,[100,100,300,500]))
    def test_different_parts_or_animals_cannot_corroborate(self):
        p=self.pair();p[1]['box']=[110,300,290,450];self.assertFalse(corroborated_parts(p,[100,100,300,500]))
    def test_small_pet_cannot_relabel_large_person_box(self):
        p=self.pair()
        for row in p:row['box']=[110,110,160,160]
        self.assertFalse(corroborated_parts(p,[100,100,300,500]))
    def test_below_floor_is_not_support(self):
        p=self.pair();p[0]['confidence']=.39;self.assertFalse(corroborated_parts(p,[100,100,300,500]))
    def test_unknown_engine_cannot_supply_an_independent_vote(self):
        p=self.pair();p[0]['source_detector_model']='unverified:pinned';self.assertFalse(corroborated_parts(p,[100,100,300,500]))
    def corrected(self,weak_half=False,face=None,consensus=False):
        item=dict(subject_type='Person',source_subject_type='Person',source_detector_model='ssdlite-coco:pinned',confidence=.97,box=[100,100,300,500])
        if consensus:item['person_model_consensus']=True
        animal=proposal('ssdlite-coco');scene=SimpleNamespace(models=SimpleNamespace(type_references=[],embedding=lambda *a:(face,None,1)),
            animal_type_embedding=lambda im:([1],None,1),checkpoint=lambda:None,scene_proposals=[self.pair()[1]],
            proposal_detector=SimpleNamespace(detect=lambda im:[]))
        top=ranks('Cat',score=.45,person=.2,second=.45)
        bottom=ranks(score=.3,person=.5)if weak_half else ranks()
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('person_animal_correction.rank_types',side_effect=[ranks(),top,top,bottom]):
            result=correct(scene,np.zeros((1080,1920,3),np.uint8),[item,animal])
        self.assertEqual(result[1],animal)
        return result[0]
    def test_whole_crop_decides_species_and_disjoint_parts_decide_presence(self):
        row=self.corrected();self.assertEqual(row['subject_type'],'Dog');self.assertEqual(row['source_subject_type'],'Person')
        self.assertNotIn('species_consensus',row)
    def test_human_half_still_vetoes_two_detector_animal_part(self):
        self.assertEqual(self.corrected(True)['subject_type'],'Person')
    def test_face_veto_survives_animal_presence_consensus(self):
        self.assertEqual(self.corrected(face=[1])['subject_type'],'Person')
    def test_person_consensus_veto_survives_animal_presence_consensus(self):
        self.assertEqual(self.corrected(consensus=True)['subject_type'],'Person')

if __name__=='__main__':unittest.main()
