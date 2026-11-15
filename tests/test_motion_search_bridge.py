import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from animal_route_runtime import collect_native_bridge


def source(key, start, stop, at, box):
    return dict(key=key,subject_type='Dog',crop_jpeg=key.encode(),crop_seconds=at,
                first_seen_seconds=start,last_seen_seconds=stop,
                review_crop_box=box,first_box=box,box=box,views=[])


class MotionSearchBridgeTests(unittest.TestCase):
    def run_bridge(self, first, second):
        detector=Mock(return_value=[])
        models=SimpleNamespace(cv2=object(),detect=detector)
        with patch('identity_video_decode.ExactFrameReader') as reader:
            result=collect_native_bridge(
                'offline.mp4',[first,second],models,
                lambda jpeg:dict(person_veto=False),dict(fps=10,proposals=[]))
            reader.return_value.close.assert_called_once()
        return result,detector.call_count

    def test_overlapping_sources_do_not_trigger_gap_search(self):
        first=source('body',0,2,0,[0,0,100,100])
        part=source('part',1,1.5,1.2,[20,0,120,100])
        result,calls=self.run_bridge(first,part)
        self.assertEqual(result['inference_calls'],0)
        self.assertEqual(calls,0)

    def test_unobserved_gap_still_gets_fresh_detections(self):
        first=source('first',0,.5,0,[0,0,100,100])
        second=source('second',1,1,1,[30,0,130,100])
        result,calls=self.run_bridge(first,second)
        self.assertGreater(calls,0)
        self.assertEqual(result['inference_calls'],calls)
    def test_fast_cross_screen_gap_schedules_observations_without_joining(self):
        first=source('first',0,0,0,[0,0,100,100])
        second=source('second',2.8,2.8,2.8,[700,0,730,30])
        result,calls=self.run_bridge(first,second)
        self.assertGreater(calls,8)
        self.assertEqual(result['observations'],0)

    def test_possible_endpoint_without_accepted_path_still_searches(self):
        first=source('first',0,0,0,[0,0,100,100])
        second=source('second',.5,.5,.5,[30,0,130,100])
        for track in (first,second):
            track['embedding']=[1.,0.]
            track['embedding_model']='dinov2-small-cls-v1:test'
        result,calls=self.run_bridge(first,second)
        self.assertGreater(result['inference_calls'],0)
        self.assertEqual(calls,result['inference_calls'])
