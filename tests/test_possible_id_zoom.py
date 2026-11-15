from unittest import TestCase
from unittest.mock import Mock
from types import SimpleNamespace

from possible_id_zoom import recrop,reconsider


def proposal(tier,iid=1):
    return dict(suggested_identity_id=iid,suggestion_tier=tier)


class ZoomPolicyTests(TestCase):
    def test_probable_and_unknown_do_not_zoom_or_rescore(self):
        for p in (proposal('probable'),None):
            rank=Mock(return_value=p)
            zoom=Mock(side_effect=AssertionError('unexpected zoom'))
            self.assertIs(reconsider(rank,None,{},1,[],zoom),p)
            rank.assert_called_once()
            zoom.assert_not_called()

    def test_possible_zooms_once_and_requires_same_name(self):
        for refined,expected in ((proposal('probable'),'probable'),(proposal('probable',2),'possible'),(None,'possible')):
            first=proposal('possible')
            rank=Mock(side_effect=[first,refined])
            zoom=Mock(return_value={'embedding':[2]})
            self.assertEqual(reconsider(rank,None,{},1,[],zoom)['suggestion_tier'],expected)
            zoom.assert_called_once()
            self.assertEqual(rank.call_count,2)

    def test_recrop_rejects_another_animal(self):
        import numpy as np
        frame=np.zeros((240,320,3),dtype=np.uint8)
        dog=dict(subject_type='Dog',confidence=.9,box=[80,70,160,155])
        other=dict(dog,box=[126,90,184,172])
        item=dict(subject_type='Dog',embedding_model='test')
        models=SimpleNamespace(detail_detections=Mock(return_value=[dog,other]),
                               embedding=Mock(return_value=([1.],'test',1.)))
        self.assertIsNone(recrop(frame,[60,50,200,190],item,models))
        models.embedding.assert_not_called()
        models.detail_detections.return_value=[dog]
        self.assertEqual(recrop(frame,[60,50,200,190],item,models)['embedding'],[1.])
        self.assertEqual(models.embedding.call_args.args[0].shape,(85,80,3))
