import os,unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from person_animal_correction import correct

def ranks(kind='Dog',score=.8,person=.1,second=.65):
    other='Cat' if kind=='Dog' else 'Dog'
    return [dict(subject_type=kind,score=score,independent_similarities=[.8,second]),
            dict(subject_type=other,score=.1,independent_similarities=[.4,.35]),
            dict(subject_type='Person',score=person,independent_similarities=[.4,.35])]

class PartialAnimal(unittest.TestCase):
    def run_case(self,sequence=None,face=None,consensus=False,proposal=None):
        item=dict(subject_type='Person',box=[100,100,300,500],confidence=.99,
                  source_subject_type='Person',person_model_consensus=consensus)
        scene=SimpleNamespace(models=SimpleNamespace(type_references=[],embedding=lambda *a:(face,None,1)),
            animal_type_embedding=lambda im:([1],None,1),checkpoint=lambda:None,
            scene_proposals=[proposal or dict(subject_type='Cat',confidence=.75,box=[110,110,290,250])],
            proposal_detector=SimpleNamespace(detect=lambda im:[]))
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('person_animal_correction.rank_types',side_effect=sequence or [ranks()]*3):
            result=correct(scene,np.zeros((1080,1920,3),np.uint8),[item])[0]
        self.assertEqual(item['subject_type'],'Person')
        return result
    def test_disjoint_animal_parts_can_correct_partial_location(self):
        row=self.run_case();self.assertEqual(row['subject_type'],'Dog');self.assertEqual(row['source_subject_type'],'Person')
    def test_cat_uses_same_safeguards(self):
        self.assertEqual(self.run_case(sequence=[ranks('Cat')]*3)['subject_type'],'Cat')
    def test_face_keeps_person(self):self.assertEqual(self.run_case(face=[1])['subject_type'],'Person')
    def test_person_consensus_keeps_person(self):self.assertEqual(self.run_case(consensus=True)['subject_type'],'Person')
    def test_pet_only_in_upper_half_cannot_change_person(self):
        self.assertEqual(self.run_case(sequence=[ranks(),ranks(),ranks(score=.3,person=.5)])['subject_type'],'Person')
    def test_close_person_references_veto(self):
        self.assertEqual(self.run_case(sequence=[ranks(second=.51)])['subject_type'],'Person')
    def test_small_pet_cannot_change_person(self):
        p=dict(subject_type='Dog',confidence=.95,box=[110,110,160,160]);self.assertEqual(self.run_case(proposal=p)['subject_type'],'Person')
    def test_pet_outside_person_cannot_change_person(self):
        p=dict(subject_type='Dog',confidence=.95,box=[250,100,450,400]);self.assertEqual(self.run_case(proposal=p)['subject_type'],'Person')
    def test_weak_location_cannot_change_person(self):
        p=dict(subject_type='Dog',confidence=.59,box=[110,110,290,250]);self.assertEqual(self.run_case(proposal=p)['subject_type'],'Person')

if __name__=='__main__':unittest.main()
