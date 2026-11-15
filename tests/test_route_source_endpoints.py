import unittest
from route_source_endpoints import reconcile

def crop(key, at, box=(0, 0, 100, 100), vector=(1., 0.)):
    return dict(key=key, subject_type='Dog', first_seen_seconds=at,
                last_seen_seconds=at, crop_seconds=at, first_box=list(box),
                box=list(box), review_crop_box=list(box), views=[],
                embedding=list(vector), embedding_model='dinov2-small-cls-v1:test')

class SourceEndpointTests(unittest.TestCase):
    def test_moves_only_fragment_not_its_drifted_siblings(self):
        a, b, loose, sibling = crop('a', 0), crop('b', 1), crop('loose', 2), crop('sibling', 2, (400, 0, 500, 100))
        owners=dict(a=0,b=0,loose=1,sibling=1)
        result, audit = reconcile([a,b,loose,sibling], owners, 10, [['a','b']])
        self.assertEqual(result, dict(a=0,b=0,loose=0,sibling=1))
        self.assertEqual([r['key']for r in audit], ['loose'])

    def test_reconnects_before_clear_later_endpoint(self):
        items=[crop('loose',0),crop('a',1),crop('b',2)]
        result,_=reconcile(items,dict(loose=1,a=0,b=0),10,[['a','b']])
        self.assertEqual(result['loose'],0)

    def test_needs_an_independently_established_path(self):
        items=[crop('a',0),crop('b',1)]
        owners=dict(a=0,b=1)
        self.assertEqual(reconcile(items,owners,10,[])[0],owners)

    def test_competing_established_paths_abstain(self):
        items=[crop('a',0),crop('b',1),crop('c',0),crop('d',1),crop('loose',2)]
        owners=dict(a=0,b=0,c=1,d=1,loose=2)
        self.assertEqual(reconcile(items,owners,10,[['a','b'],['c','d']])[0],owners)

    def test_independent_established_paths_are_locked(self):
        items=[crop('a',0),crop('b',1),crop('c',2),crop('d',3)]
        owners=dict(a=0,b=0,c=1,d=1)
        self.assertEqual(reconcile(items,owners,10,[['a','b'],['c','d']])[0],owners)

    def test_same_time_separated_source_veto_is_preserved(self):
        items=[crop('a',0),crop('b',1),crop('loose',2),crop('peer',2,(400,0,500,100))]
        owners=dict(a=0,b=0,loose=1,peer=0)
        self.assertEqual(reconcile(items,owners,10,[['a','b']])[0],owners)

    def test_poor_appearance_or_large_gap_does_not_join(self):
        for target in (crop('loose',2,vector=(0.,1.)),crop('loose',5)):
            items=[crop('a',0),crop('b',1),target]
            owners=dict(a=0,b=0,loose=1)
            self.assertEqual(reconcile(items,owners,10,[['a','b']])[0],owners)
