import unittest
import numpy as np
from cat_fragment_alias import next_sample, local_proposals
from types import SimpleNamespace


def path(x=10, velocity=0, observed=True):
    return dict(box=[x, 20, x+40, 60], seen=0., velocity=np.asarray([velocity, 0.]),
                history={0: dict(observed=observed)})


class SamplingTests(unittest.TestCase):
    def test_one_stationary_cat_uses_half_second_location_checks(self):
        self.assertEqual(next_sample(0, 30., 450, [path()], []), 15)

    def test_moving_or_nearby_cats_stay_dense(self):
        self.assertEqual(next_sample(0, 30., 450, [path(velocity=100)], []), 4)
        self.assertEqual(next_sample(0, 30., 450, [path(), path(80)], []), 4)

    def test_lost_or_separated_cats_keep_quarter_second_search(self):
        self.assertEqual(next_sample(0, 30., 450, [path(observed=False)], []), 8)
        self.assertEqual(next_sample(0, 30., 450, [path(), path(300)], []), 8)

    def test_native_anchor_precedes_sampling_interval(self):
        t=dict(key='native', subject_type='Cat', first_seen_seconds=.1,
               last_seen_seconds=.1, first_box=[10,20,50,60], box=[10,20,50,60])
        self.assertEqual(next_sample(0, 30., 450, [path()], [t]), 3)

    def test_distant_anchor_does_not_scan_old_context_on_every_frame(self):
        from unittest.mock import Mock
        t=dict(key='future', subject_type='Cat', first_seen_seconds=10.,
               last_seen_seconds=10., first_box=[10,20,50,60], box=[10,20,50,60])
        detector=SimpleNamespace(detect=Mock(), people=['full-scene-person'])
        self.assertEqual(local_proposals(detector, np.zeros((480,640,3),np.uint8), [t], 30., 0), [])
        detector.detect.assert_not_called()

    def test_active_native_context_scans_original_pixels_and_restores_people(self):
        seen=[]
        def detect(image):
            seen.append(image.copy())
            detector.people=['local-only-person']
            return [dict(subject_type='Cat', confidence=.9, box=[10,20,50,60])]
        detector=SimpleNamespace(detect=detect, people=['full-scene-person'])
        frame=np.full((480,640,3), 42, np.uint8)
        t=dict(key='native', subject_type='Cat', first_seen_seconds=0.,last_seen_seconds=1.,first_box=[10,20,50,60],box=[10,20,50,60])
        result=local_proposals(detector,frame,[t],30.,0)
        self.assertEqual(len(result),1)
        self.assertTrue(np.all(frame==42) and np.all(seen[0]==42))
        self.assertEqual(detector.people,['full-scene-person'])

    def test_expired_native_context_is_not_scanned(self):
        from unittest.mock import Mock
        detector=SimpleNamespace(detect=Mock(),people=[])
        t=dict(key='old',subject_type='Cat',first_seen_seconds=0.,last_seen_seconds=.1,first_box=[10,20,50,60],box=[10,20,50,60])
        self.assertEqual(local_proposals(detector,np.zeros((480,640,3),np.uint8),[t],30.,60),[])
        detector.detect.assert_not_called()

    def test_broad_native_cat_anchor_can_seed_a_contained_fresh_body(self):
        from unittest.mock import patch
        from cat_vector_tracker import follow
        native=dict(key='0:Cat:[0, 0, 90, 40]', subject_type='Unknown',
                    first_seen_seconds=0.,last_seen_seconds=0.,
                    first_box=[0,0,90,40],box=[0,0,90,40])
        data=dict(fps=10.,rows={'0':[dict(subject_type='Cat',confidence=.9,box=[20,0,70,40])]})
        with patch.dict('os.environ',BLINK_CAT_FRAGMENT_ALIASES='1'):
            routes,_=follow(data,[native])
            self.assertEqual(len(routes),1)
            routes,_=follow(data,[dict(native,confirmed=True)])
            self.assertEqual(routes,[])
            routes,_=follow(data,[dict(native,subject_type='Dog')])
            self.assertEqual(routes,[])
        with patch.dict('os.environ',BLINK_CAT_FRAGMENT_ALIASES='0'):
            routes,_=follow(data,[native])
            self.assertEqual(routes,[])


if __name__ == '__main__':
    unittest.main()
