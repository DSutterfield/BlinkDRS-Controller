import unittest
import numpy as np
import cv2
from route_source_crops import SourceCrops

class SourceCropTests(unittest.TestCase):
    def test_stored_jpeg_is_identical_to_original_direct_crop(self):
        image=np.random.default_rng(17).integers(0,256,(1080,1920,3),dtype=np.uint8)
        box=[100.2,200.3,180.4,300.2];a,b,c,d=map(round,box)
        store=SourceCrops(cv2);store.remember(4,image,[dict(box=box)])
        ok,expected=cv2.imencode('.jpg',image[b:d,a:c],[cv2.IMWRITE_JPEG_QUALITY,85])
        self.assertTrue(ok);self.assertEqual(store.jpeg(4,box).tobytes(),expected.tobytes())
        self.assertLess(store.bytes,image.nbytes//100)
        store.remember(4,image,[dict(box=box)])
        self.assertEqual(store.bytes,expected.nbytes)
    def test_store_does_not_retain_a_mutable_frame_reference(self):
        image=np.full((100,100,3),60,np.uint8);store=SourceCrops(cv2)
        store.remember(0,image,[dict(box=[10,10,50,50])]);original=store.jpeg(0,[10,10,50,50]).tobytes()
        image[:]=240
        self.assertEqual(store.jpeg(0,[10,10,50,50]).tobytes(),original)
        self.assertIsNone(store.jpeg(1,[10,10,50,50]))
    def test_outside_frame_is_rejected_without_clamping_source_pixels(self):
        store=SourceCrops(cv2)
        with self.assertRaisesRegex(ValueError,'escapes'):store.remember(0,np.zeros((10,10,3),np.uint8),[dict(box=[-1,0,9,9])])
