import unittest
from types import SimpleNamespace
from unittest.mock import patch,Mock
import numpy as np
from detector_species import context_corrections
from route_bridge_search import extended_pair
from route_species import clear_reference_species


def ranks(kind,score,second=.2,support=(.8,.7)):
    return [dict(subject_type=kind,score=score,independent_similarities=list(support))]+[
        dict(subject_type=k,score=second,independent_similarities=[.5,.45])for k in ('Cat','Dog','Person')if k!=kind]


class ContextSpeciesTests(unittest.TestCase):
    def scene(self):
        box=[625,481,722,638]
        raw=dict(subject_type='Dog',source_subject_type='Dog',confidence=.47,box=box,
                 source_detector_model='ssdlite-coco:test')
        scene=SimpleNamespace(models=SimpleNamespace(type_references=[]),raw_cache={},
            raw_animal_locations=[raw],scene_proposals=[dict(subject_type='Cat',confidence=.65,box=box)])
        scene.animal_type_embedding=lambda crop:([1.]if crop.shape[1]<150 else[2.],'model',1.)
        return scene

    def test_blocked_location_needs_independent_scene_and_context_support(self):
        scene=self.scene()
        with patch('subject_type_check.rank_types',side_effect=[ranks('Dog',.67),ranks('Cat',.57,.3,(.66,.53))]):
            result=context_corrections(scene,np.zeros((1080,1920,3),np.uint8),[])
        self.assertEqual(len(result),1);self.assertEqual(result[0]['species_consensus'],'Cat')

    def test_strong_contrary_reference_result_is_preserved(self):
        with patch('subject_type_check.rank_types',return_value=ranks('Dog',.9)):
            result=context_corrections(self.scene(),np.zeros((1080,1920,3),np.uint8),[])
        self.assertEqual(result,[])

    def test_failed_context_cannot_publish_a_blocked_location(self):
        with patch('subject_type_check.rank_types',side_effect=[ranks('Dog',.67),ranks('Cat',.54,.3)]):
            result=context_corrections(self.scene(),np.zeros((1080,1920,3),np.uint8),[])
        self.assertEqual(result,[])

    def test_context_cannot_use_another_animal(self):
        neighbor=dict(subject_type='Dog',confidence=.9,box=[740,500,760,620])
        with patch('subject_type_check.rank_types',return_value=ranks('Dog',.67)):
            result=context_corrections(self.scene(),np.zeros((1080,1920,3),np.uint8),[neighbor])
        self.assertEqual(result,[neighbor])

    def test_person_region_cannot_create_an_animal(self):
        person=dict(subject_type='Person',confidence=.95,box=[500,400,800,800])
        with patch('subject_type_check.rank_types',side_effect=AssertionError('covered Person must not be retyped')):
            result=context_corrections(self.scene(),np.zeros((1080,1920,3),np.uint8),[person])
        self.assertEqual(result,[person])


class BridgeSearchTests(unittest.TestCase):
    def rows(self):
        rows=[dict(key=str(i),first_seen_seconds=at,last_seen_seconds=at,subject_type=kind,
                   quality_score=1.,embedding_model='dinov2-small-cls-v1:test',embedding=[1.,0.])
              for i,(at,kind)in enumerate([(0,'Cat'),(1,'Cat'),(6,'Cat'),(7,'Unknown')])]
        return rows,[{'0','1'},{'2','3'}],{r['key']:r for r in rows}

    def test_unknown_is_not_a_different_species(self):
        rows,groups,by=self.rows()
        self.assertTrue(extended_pair(rows[1],rows[2],groups,by))

    def test_concurrent_individuals_cannot_get_an_extended_bridge(self):
        rows,groups,by=self.rows();rows[0]['last_seen_seconds']=8
        self.assertFalse(extended_pair(rows[1],rows[2],groups,by))

    def test_different_known_species_cannot_get_an_extended_bridge(self):
        rows,groups,by=self.rows();rows[3]['subject_type']='Dog'
        self.assertFalse(extended_pair(rows[1],rows[2],groups,by))

    def test_singletons_or_different_appearances_do_not_get_extended_search(self):
        rows,groups,by=self.rows();self.assertFalse(extended_pair(rows[1],rows[2],[{'1'},{'2'}],by))
        rows[2]['embedding']=rows[3]['embedding']=[0.,1.]
        self.assertFalse(extended_pair(rows[1],rows[2],groups,by))


class ReferenceSpeciesTests(unittest.TestCase):
    def answer(self,kind,first,second,other):
        rr=ranks(kind,.6,.2,(first,second))
        next(r for r in rr if r['subject_type']in('Cat','Dog')and r['subject_type']!=kind)['independent_similarities']=[other,other-.02]
        return dict(quality_score=1.,person_veto=False,type_ranks=rr)

    def test_clear_dog_reference_survives_weaker_cat_view(self):
        self.assertEqual(clear_reference_species([self.answer('Dog',.756,.666,.581),self.answer('Cat',.721,.662,.706)]),'Dog')

    def test_conflicting_clear_references_do_not_choose_arbitrarily(self):
        self.assertIsNone(clear_reference_species([self.answer('Dog',.85,.8,.6),self.answer('Cat',.85,.8,.6)]))

    def test_person_veto_and_low_quality_are_respected(self):
        a=self.answer('Dog',.85,.8,.6);a['person_veto']=True
        self.assertIsNone(clear_reference_species([a]));a['person_veto']=False;a['quality_score']=.1
        self.assertIsNone(clear_reference_species([a]))


if __name__=='__main__':unittest.main()
