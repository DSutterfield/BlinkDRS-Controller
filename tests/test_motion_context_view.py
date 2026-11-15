import unittest
from types import SimpleNamespace
from unittest.mock import patch,Mock
import numpy as np
from identity_models import LocalModels
from animal_route_runtime import collect_native_bridge

class MotionContextTests(unittest.TestCase):
    def test_original_pixels_and_full_frame_zones_are_preserved(self):
        frame=np.arange(300*400*3,dtype=np.uint8).reshape(300,400,3);original=frame.copy()
        model=SimpleNamespace(detector_version='pinned-model')
        results=dict(labels=np.array([17,18,1]),scores=np.array([.8,.3,.99]),boxes=np.array([[5,6,25,26],[30,40,50,60],[0,0,50,50]]))
        def infer(models,views,checkpoint):
            view,x,y=views[0];self.assertTrue(np.shares_memory(frame,view));self.assertEqual(view.shape,(100,100,3))
            yield view,x,y,results
        with patch('ssd_views.iter_ssd_views',side_effect=infer),patch('identity_motion_zones.permits',side_effect=lambda m,b,shape:shape==frame.shape and b[0]<120):
            rows=LocalModels.animal_location_view(model,frame,(100,120,100,100))
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['box'],[105,126,125,146]);self.assertEqual(rows[0]['subject_type'],'Cat')
        np.testing.assert_array_equal(frame,original)

    def test_gap_retains_wide_view_and_bounds_context_windows(self):
        def source(key,at,box):return dict(key=key,crop_seconds=at,subject_type='Cat',crop_jpeg=b'crop',first_seen_seconds=at,last_seen_seconds=at,review_crop_box=box,first_box=box,box=box,views=[])
        model=SimpleNamespace(cv2=object(),detect=Mock(return_value=[]),animal_location_view=Mock(return_value=[]))
        image=np.zeros((1000,1000,3),np.uint8)
        data=dict(fps=10,proposals=[])
        with patch('identity_video_decode.ExactFrameReader')as reader:
            reader.return_value.read.return_value=image
            result=collect_native_bridge('copy.mp4',[source('first',0,[100,100,200,200]),source('last',2.8,[700,100,800,200])],model,lambda j:dict(person_veto=False),data)
        self.assertGreater(result['context_calls'],0);self.assertLessEqual(result['context_calls'],4*result['inference_calls']);self.assertEqual(model.detect.call_count,result['inference_calls'])
        for call in model.animal_location_view.call_args_list:
            x,y,w,h=call.args[1];self.assertTrue(0<=x<=1000-w and 0<=y<=1000-h);self.assertIn((w,h),((384,384),(512,512)))
        self.assertEqual(data['proposals'],[])
