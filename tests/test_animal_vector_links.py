import unittest
from unittest.mock import patch

from animal_vector_links import refine


def crop(key, seconds, box):
    return dict(key=key,subject_type='Unknown',crop_seconds=seconds,
                first_seen_seconds=seconds,last_seen_seconds=seconds,
                review_crop_box=box,first_box=box,box=box,views=[])


class AnimalVectorLinkTests(unittest.TestCase):
    def test_strong_fresh_box_can_be_corroborated_by_near_future_native(self):
        from cat_vector_tracker import corroborated_seed
        d=dict(box=[0,0,100,100],confidence=.8,fresh=True)
        self.assertTrue(corroborated_seed(d,0,4,[0,0,100,100],10,True,2.25))
        for other,at in ((dict(d,confidence=.7),4),(dict(d,fresh=False),4),(d,6)):
            self.assertFalse(corroborated_seed(other,0,at,[0,0,100,100],10,True,2.25))
    def test_two_fresh_observations_need_a_full_second_and_native_endpoints(self):
        first=crop('first',0,[0,0,100,100])
        last=crop('last',1,[80,0,180,100])
        owners={'first':0,'last':None}
        data=dict(fps=10,proposals=[dict(frame=at,box=[at*8,0,at*8+100,100],confidence=.9,subject_type='Dog')for at in (0,10)])
        result,_=refine(data,[first,last],owners)
        self.assertEqual(result['first'],result['last'])
        last=crop('last',.5,[40,0,140,100])
        data['proposals'][-1]=dict(frame=5,box=[40,0,140,100],confidence=.9,subject_type='Dog')
        self.assertEqual(refine(data,[first,last],owners)[0],owners)
    def test_extension_cannot_erase_two_established_paths(self):
        from animal_vector_links import groups
        native=[crop(k,0,[0,0,100,100])for k in ('a','b','c','d')]
        extension=[dict(keys=['a','b','c','d'],fresh_frames=[0,5,10],path_id=0)]
        original=[dict(keys=['a','b'],fresh_frames=[0,5,10],path_id=0),dict(keys=['c','d'],fresh_frames=[0,5,10],path_id=1)]
        def audit():return dict(source_paths={k:[]for k in ('a','b','c','d')},reservations=[])
        with patch('animal_vector_links._groups',side_effect=[(extension,audit()),(original,audit())]):
            accepted,_=groups(dict(fps=10,proposals=[]),native)
        self.assertEqual({frozenset(g['keys'])for g in accepted},{frozenset(('a','b')),frozenset(('c','d'))})
    def test_native_endpoints_need_fresh_detector_continuity(self):
        first=crop('first',0,[0,0,100,100])
        last=crop('last',1,[80,0,180,100])
        owners={'first':0,'last':None}
        data=dict(fps=10,proposals=[])
        result,_=refine(data,[first,last],owners)
        self.assertEqual(result,owners)
        data['proposals']=[
            dict(frame=at,box=[at*8,0,at*8+100,100],confidence=.9,subject_type='Dog')
            for at in (0,5,10)
        ]
        result,_=refine(data,[first,last],owners)
        self.assertEqual(result['first'],result['last'])

    def test_merged_detector_box_cannot_join_two_simultaneously_observed_animals(self):
        first=crop('first',0,[0,0,100,100])
        second=crop('second',0,[200,0,300,100])
        owners={'first':0,'second':1}
        data=dict(fps=10,proposals=[
            dict(frame=at,box=[0,0,300,100],confidence=.9,subject_type='Cat')
            for at in (0,5,10)
        ])
        result,_=refine(data,[first,second],owners)
        self.assertEqual(result,owners)
