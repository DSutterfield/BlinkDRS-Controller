from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from crossing_tracker import episodes
from identity_video_decode import ExactFrameReader


class CrossingTests(TestCase):
    def test_cat_endpoints_use_cat_embeddings_and_ignore_dogs(self):
        import numpy as np
        from unittest.mock import Mock
        from crossing_tracker import detect_pairs
        frame=np.zeros((320,400,3),dtype=np.uint8)
        cats=[dict(subject_type='Cat',confidence=.9,box=b) for b in ([20,80,100,180],[180,80,260,180])]
        dog=dict(subject_type='Dog',confidence=.99,box=[280,80,360,180])
        frames=SimpleNamespace(fps=30.,count=1,image=lambda _:frame,check=lambda:None)
        models=SimpleNamespace(detect=Mock(return_value=cats+[dog]),embedding=Mock(side_effect=[([1.,0.],'m',1.),([0.,1.],'m',1.)]))
        tracks=[dict(subject_type='Cat',first_seen_seconds=0.,last_seen_seconds=0.) for _ in range(2)]
        pairs=detect_pairs(frames,models,tracks,{'a':(0,cats[0]['box']),'b':(0,cats[1]['box'])})
        self.assertEqual(pairs[0][0],[c['box'] for c in cats])
        self.assertEqual([c.args[1] for c in models.embedding.call_args_list],['Cat','Cat'])

    def test_joint_assignment_compares_both_orders(self):
        import numpy as np
        f=SimpleNamespace(fps=30.)
        boxes=[[10,10,75,80],[120,10,185,80]]
        a=np.array([1.,0.])
        b=np.array([0.,1.])
        pairs={0:(boxes,[a,b]),24:(boxes,[b,a])}
        with patch('crossing_tracker.flow',return_value=True):
            self.assertEqual(list(episodes(f,pairs)),[(0,24,(1,0))])

    def test_exact_decode_never_uses_index_seek(self):
        class Capture:
            def __init__(self,path): self.pos=0
            def grab(self): self.pos+=1;return True
            def read(self):
                value=self.pos
                self.pos+=1
                return True,value
            def set(self,*args): raise AssertionError('indexed seek')
            def release(self): pass
        reader=ExactFrameReader('example',SimpleNamespace(VideoCapture=Capture))
        try:
            self.assertEqual([reader.read(i) for i in [3,7,2,3]],[3,7,2,3])
        finally:
            reader.close()

    def test_expanded_detail_can_replace_an_existing_pair(self):
        import numpy as np
        from unittest.mock import Mock
        from crossing_tracker import detect_pairs

        frame=np.zeros((320,400,3),dtype=np.uint8)
        def dog(box):
            return dict(subject_type='Dog',confidence=.9,box=box)
        small=[dog([50,110,110,170]),dog([180,110,240,170])]
        full=[dog([50,90,130,210]),dog([180,90,260,210])]
        frames=SimpleNamespace(fps=30.,count=1,image=lambda _:frame,check=lambda:None)
        models=SimpleNamespace(detect=Mock(return_value=small),
                               detail_detections=Mock(return_value=full),
                               embedding=Mock(side_effect=[([1.,0.],'m',1.),([0.,1.],'m',1.),
                                                           ([1.,0.],'m',1.),([0.,1.],'m',1.)]))
        dogs=[dict(first_seen_seconds=0.,last_seen_seconds=0.) for _ in range(2)]
        anchors={'a':(0,small[0]['box']),'b':(0,small[1]['box'])}
        cache={}
        ordinary=detect_pairs(frames,models,dogs,anchors,include_detail=True,base_cache=cache)
        models.detail_detections.assert_not_called()
        expanded=detect_pairs(frames,models,dogs,anchors,include_detail=True,base_cache=cache,expanded_only=True)
        self.assertEqual(ordinary[0][0],[d['box'] for d in small])
        self.assertEqual(expanded[0][0],[d['box'] for d in full])
        models.detect.assert_called_once()
        self.assertGreater(models.detail_detections.call_args.args[1][3],full[0]['box'][3])
