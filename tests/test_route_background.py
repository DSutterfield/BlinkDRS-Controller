import unittest
import numpy as np
import cv2
from route_background import Background
from cat_vector_tracker import follow

class BackgroundTests(unittest.TestCase):
    def test_local_detector_gets_a_chance_before_static_crop_is_screened(self):
        import os
        from types import SimpleNamespace
        from unittest.mock import patch,Mock
        from animal_route_runtime import run
        events=[];roi=dict(subject_type='Cat',confidence=.9,box=[20,20,100,100])
        background=Mock()
        background.screen.side_effect=lambda tracks,proposals,**kwargs:(events.append(('screen',proposals))or(tracks,[]))
        def collect(*args,**kwargs):events.append(('collect',None));return dict(proposals=[roi]),dict()
        presence=Mock();presence.evidence={}
        models=SimpleNamespace(cv2=object(),pet_version='model')
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1',BLINK_MOTION_BACKGROUND_FILTER='1'),patch('route_background.Background',return_value=background),patch('animal_route_runtime.presence_reader',return_value=presence),patch('animal_route_runtime.collect',side_effect=collect),patch('animal_route_runtime.collect_native_bridge',return_value={}),patch('animal_review_routes.recover',return_value=([],{})):
            run('offline.mp4',[],models)
        self.assertEqual(events,[('collect',None),('screen',[roi])])
    def setUp(self):
        self.background=Background.__new__(Background)
        self.background.cv2=cv2;self.background.fps=10
        self.background.median=np.full((100,100),40,np.uint8)
        self.background.frames={0:self.background.median.copy()}
        self.track=dict(key='crop',subject_type='Unknown',crop_seconds=0,review_crop_box=[20,20,100,100])
    def test_static_uncorroborated_unknown_is_screened(self):
        kept,rejected=self.background.screen([self.track],[])
        self.assertEqual(kept,[]);self.assertEqual(rejected[0]['key'],'crop')
    def test_resting_animal_with_independent_box_is_preserved(self):
        kept,rejected=self.background.screen([self.track],[dict(subject_type='Cat',confidence=.5,box=[20,20,100,100])])
        self.assertEqual(kept,[self.track]);self.assertEqual(rejected,[])
    def test_visible_unknown_foreground_is_preserved(self):
        self.background.frames[0][10:50,10:50]=120
        self.assertEqual(self.background.screen([self.track],[])[0],[self.track])
    def test_dog_screen_requires_weak_type_zero_motion_and_no_independent_box(self):
        track=dict(self.track,subject_type='Dog')
        self.assertEqual(self.background.screen([track],[],lambda t:True)[0],[])
        self.assertEqual(self.background.screen([track],[],lambda t:False)[0],[track])
        independent=dict(subject_type='Dog',confidence=.8,box=track['review_crop_box'],frame=3)
        self.assertEqual(self.background.screen([track],[independent],lambda t:True)[0],[track])
        self.background.frames[0][10:50,10:50]=120
        self.assertEqual(self.background.screen([track],[],lambda t:True)[0],[track])
    def test_cat_label_does_not_override_three_background_checks(self):
        track=dict(self.track,subject_type='Cat')
        same_frame=dict(subject_type='Cat',confidence=.8,box=track['review_crop_box'],frame=0)
        self.assertEqual(self.background.screen([track],[same_frame],lambda t:True)[0],[])
        self.assertEqual(self.background.screen([track],[],lambda t:False)[0],[track])
        self.assertEqual(self.background.screen([dict(track,confirmed=True)],[],lambda t:True)[0],[dict(track,confirmed=True)])
        independent=dict(same_frame,frame=3)
        self.assertEqual(self.background.screen([track],[independent],lambda t:True)[0],[track])
    def test_confirmed_unknown_cat_and_accepted_identity_are_preserved(self):
        for changes in (dict(subject_type='Cat'),dict(confirmed=True),dict(identity_id=4),dict(analysis_excluded=True)):
            track=dict(self.track,**changes)
            self.assertEqual(self.background.screen([track],[])[0],[track])
    def test_motionless_window_skips_search_but_shadow_change_does_not(self):
        image=self.background.median.copy()
        self.assertFalse(self.background.changed(image,(0,0,200,200)))
        image[10:50,10:50]=90
        self.assertTrue(self.background.changed(image,(0,0,200,200)))

class ExtendedReservationTests(unittest.TestCase):
    def source(self,key,at,box):
        return dict(key=key,crop_seconds=at,subject_type='Unknown',first_seen_seconds=at,last_seen_seconds=at,review_crop_box=box,first_box=box,box=box,views=[])
    def test_small_missing_detection_does_not_expire_known_path(self):
        first=self.source('first',0,[0,0,100,100]);last=self.source('last',1.1,[0,0,100,100])
        rows={str(at):[dict(subject_type='Cat',box=[0,0,100,100],confidence=.9)]for at in (0,11)}
        paths,_=follow(dict(fps=10,rows=rows),[first,last],native=[first,last],allow_parts=True,max_gap=2.25)
        self.assertEqual(len(paths),1)
        legacy,_=follow(dict(fps=10,rows=rows),[first,last],native=[first,last],allow_parts=True)
        self.assertEqual(len(legacy),2)
    def test_distant_new_animal_is_not_attached_to_reserved_path(self):
        first=self.source('first',0,[0,0,100,100]);last=self.source('last',1.1,[400,0,500,100])
        rows={'0':[dict(subject_type='Cat',box=[0,0,100,100],confidence=.9)],'11':[dict(subject_type='Cat',box=[400,0,500,100],confidence=.9)]}
        paths,_=follow(dict(fps=10,rows=rows),[first,last],native=[first,last],allow_parts=True,max_gap=2.25)
        self.assertEqual(len(paths),2)
