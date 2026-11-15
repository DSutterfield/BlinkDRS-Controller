import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from cat_path_candidates import unresolved_cat_fragment
from cat_vector_tracker import follow
from review_path_policy import compatible

class CatShadowTests(unittest.TestCase):
    def test_stationary_cat_keeps_one_observed_vector_path(self):
        from tests.test_cat_vectors import native,detection
        paths,_=follow(dict(fps=10.,rows={str(i):[detection(10)] for i in range(0,10,2)}),[native('a',10)])
        self.assertEqual(len(paths),1)
        self.assertEqual(paths[0]['samples'],5)

    def test_indistinguishable_competing_boxes_abstain(self):
        from tests.test_cat_vectors import native,detection
        paths,audit=follow(dict(fps=10.,rows={'0':[detection(10),detection(10)],'2':[detection(10)]}),[native('a',10),native('b',10)])
        self.assertEqual(audit['reservations'],[dict(frame=2,reserved=[0,1])])

    def test_unknown_type_is_not_presence_confirmation(self):
        t=dict(key='0:Cat:[20, 40, 120, 120]',first_box=[20,40,120,120],subject_type='Unknown')
        self.assertTrue(unresolved_cat_fragment(t))
        self.assertFalse(unresolved_cat_fragment(dict(t,confirmed=True)))
        self.assertFalse(unresolved_cat_fragment(dict(t,key='0:Dog:[20, 40, 120, 120]')))
        self.assertFalse(unresolved_cat_fragment(dict(t,key='manual')))

    def pair(self,kind='Cat',start=1.):
        a=dict(key='a',subject_type=kind,first_seen_seconds=0.,last_seen_seconds=1.)
        b=dict(key='b',subject_type=kind,first_seen_seconds=start,last_seen_seconds=2.)
        a['box']=[20,40,120,120];b['first_box']=[20,40,120,120]
        p=[dict(method='dense_cat_occupancy',left='a',right='b',seconds=1.,body_box=[20,40,120,120],left_box=a['box'],right_box=b['first_box'],confidence=.9,samples=10,ambiguous=False)]
        return [dict(a,_review_touch_pairs=p),dict(b,_review_touch_pairs=p)]

    def test_shared_instant_requires_symmetric_observed_cat_certificate(self):
        pair=self.pair();self.assertTrue(compatible(pair))
        self.assertFalse(compatible([dict(t,_review_touch_pairs=[]) for t in pair]))
        pair[1]['_review_touch_pairs']=[];self.assertFalse(compatible(pair))

    def test_positive_duration_overlap_and_dog_touch_are_never_relaxed(self):
        self.assertFalse(compatible(self.pair(start=.9)))
        self.assertFalse(compatible(self.pair(kind='Dog')))

    def test_local_boundary_proof_does_not_bypass_remote_wire_guard(self):
        from pc_helper_wire import validate_review_links
        pair=[dict(t,_review_link_keys=['a','b']) for t in self.pair()]
        with self.assertRaisesRegex(ValueError,'Concurrent'):validate_review_links(pair)
