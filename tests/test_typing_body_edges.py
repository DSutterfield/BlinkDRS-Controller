import hashlib
import unittest
from unittest.mock import patch
from person_animal_correction import supported_kind
from route_body_partition import partition
from animal_route_runtime import search_grid


class TypingBodyEdges(unittest.TestCase):
    def ranks(self,kind='Dog',score=.9,second=.05,support=(.8,.7)):
        return [dict(subject_type=kind,score=score,independent_similarities=support)]+[
            dict(subject_type=k,score=second,independent_similarities=(.4,.3))
            for k in ('Person','Cat','Dog') if k!=kind]

    def test_clear_dog_can_be_checked(self):
        self.assertEqual(supported_kind(self.ranks(),1),'Dog')

    def test_person_and_weak_evidence_cannot_change_person(self):
        for ranks,quality in [(self.ranks('Person'),1),(self.ranks(score=.6),1),
                              (self.ranks(second=.7),1),(self.ranks(support=(.8,)),1),
                              (self.ranks(support=(.8,.4)),1),(self.ranks(),.1)]:
            self.assertIsNone(supported_kind(ranks,quality))

    def fixture(self,times):
        rows=[]
        features={}
        for i,(at,kind)in enumerate(times):
            raw=str(i).encode();rows.append(dict(key=str(i),crop_seconds=at,crop_jpeg=raw,
                review_crop_box=[0,0,100,100],views=[]))
            features[hashlib.sha256(raw).hexdigest()]=dict(embedding=[1.,0.]if kind=='a'else[0.,1.],quality_score=1.)
        def presence(raw):return {}
        presence.evidence=features
        return rows,{r['key']:0 for r in rows},presence

    def test_repeated_interleaved_bodies_split(self):
        rows,owners,presence=self.fixture([(0,'a'),(2,'a'),(1,'b'),(3,'b')])
        result,audit=partition(rows,owners,presence,**self.body_proof(rows,presence))
        self.assertEqual(result['0'],result['1']);self.assertEqual(result['2'],result['3'])
        self.assertNotEqual(result['0'],result['2']);self.assertEqual(len(audit),1)

    def test_changing_view_in_sequence_does_not_split(self):
        rows,owners,presence=self.fixture([(0,'a'),(1,'a'),(2,'b'),(3,'b')])
        self.assertEqual(partition(rows,owners,presence)[0],owners)

    def test_one_unusual_crop_does_not_split(self):
        rows,owners,presence=self.fixture([(0,'a'),(1,'a'),(2,'b'),(3,'a')])
        self.assertEqual(partition(rows,owners,presence)[0],owners)

    def test_saved_views_can_establish_repeated_body(self):
        rows,owners,presence=self.fixture([(0,'a'),(3,'a'),(1,'b'),(2,'b')])
        rows[0]['views']=[dict(seconds=3,box=[0,0,100,100],crop_jpeg=rows[1]['crop_jpeg'])]
        rows.pop(1);owners.pop('1')
        result,_=partition(rows,owners,presence,**self.body_proof(rows,presence))
        self.assertNotEqual(result['0'],result['2']);self.assertEqual(result['2'],result['3'])

    def body_proof(self,rows,presence):
        first=next(r for r in rows if presence.evidence[hashlib.sha256(r['crop_jpeg']).hexdigest()]['embedding']==[1.,0.])
        second=next(r for r in rows if presence.evidence[hashlib.sha256(r['crop_jpeg']).hexdigest()]['embedding']==[0.,1.])
        proposals=[dict(frame=15,box=box,confidence=.9,subject_type='Dog',proposal_source='observed-body')
                   for box in ([0,0,100,100],[70,60,170,160])]
        return dict(data=dict(proposals=proposals),jpeg_at=lambda frame,box:first['crop_jpeg']if box[0]==0 else second['crop_jpeg'],body_support=lambda t,frame,box:True)

    def test_one_animal_can_change_appearance_and_return_from_shadow(self):
        rows,owners,presence=self.fixture([(0,'a'),(3,'a'),(1,'b'),(2,'b')])
        data=dict(proposals=[dict(frame=at,box=[0,0,100,100],confidence=.9,
            subject_type='Dog',proposal_source='observed-body')for at in range(4)])
        self.assertEqual(partition(rows,owners,presence,data=data,jpeg_at=lambda at,box:rows[at]['crop_jpeg'])[0],owners)

    def test_contained_head_box_is_not_a_second_body(self):
        rows,owners,presence=self.fixture([(0,'a'),(3,'a'),(1,'b'),(2,'b')])
        proof=self.body_proof(rows,presence);proof['data']['proposals'][1]['box']=[10,10,50,50]
        self.assertEqual(partition(rows,owners,presence,**proof)[0],owners)

    def test_unrelated_background_boxes_cannot_split_a_path(self):
        rows,owners,presence=self.fixture([(0,'a'),(3,'a'),(1,'b'),(2,'b')])
        proof=self.body_proof(rows,presence);proof['body_support']=lambda t,frame,box:False
        self.assertEqual(partition(rows,owners,presence,**proof)[0],owners)

    def test_occluded_pair_uses_exclusive_joint_assignment(self):
        rows,owners,presence=self.fixture([(0,'a'),(3,'a'),(1,'b'),(2,'b')])
        proof=self.body_proof(rows,presence);old=proof['jpeg_at']
        presence.evidence[hashlib.sha256(b'occluded').hexdigest()]=dict(embedding=[.76,.65],quality_score=1.)
        proof['jpeg_at']=lambda at,box:b'occluded'if box[0]==0 else old(at,box)
        result,_=partition(rows,owners,presence,**proof)
        self.assertNotEqual(result['0'],result['2'])

    def test_two_boxes_preferring_one_body_cannot_force_a_second(self):
        rows,owners,presence=self.fixture([(0,'a'),(3,'a'),(1,'b'),(2,'b')])
        proof=self.body_proof(rows,presence)
        presence.evidence[hashlib.sha256(b'same-body').hexdigest()]=dict(embedding=[.76,.65],quality_score=1.)
        proof['jpeg_at']=lambda at,box:b'same-body'
        self.assertEqual(partition(rows,owners,presence,**proof)[0],owners)

    def test_grid_covers_all_edges_without_partial_tiles(self):
        for width,height in [(1920,1080),(640,480),(300,200),(1280,720)]:
            windows=search_grid(width,height)
            for x,y in [(0,0),(width-1,0),(0,height-1),(width-1,height-1),(width//2,height//2)]:
                self.assertTrue(any(a<=x<a+w and b<=y<b+h for a,b,w,h in windows))
            self.assertTrue(all(0<=a<a+w<=width and 0<=b<b+h<=height for a,b,w,h in windows))

    def test_resolver_guess_is_not_its_own_detector_corroboration(self):
        from route_species import resolve
        row=dict(key='0:Cat:[0,0,100,100]',subject_type='Dog',crop_seconds=0,
                 review_crop_box=[0,0,100,100],crop_jpeg=b'cat',views=[])
        evidence=dict(quality_score=1.,person_veto=False,type_ranks=self.ranks('Cat',.7,.2))
        self.assertEqual(resolve([row],lambda raw:evidence)[0],'Cat')

    def test_two_crops_from_one_detector_are_not_two_models(self):
        from detector_species import agreement
        proposals=[dict(subject_type='Cat',confidence=.99,box=[0,0,100,100],
                        detector_model='ssdlite-coco:test')for _ in range(4)]
        self.assertIsNone(agreement([0,0,100,100],proposals))
        proposals.append(dict(proposals[0],confidence=.6,detector_model='yolo11s-cat-onnx-v1:test'))
        self.assertEqual(agreement([0,0,100,100],proposals),'Cat')

    def test_converted_type_cannot_vote_as_original_detector_type(self):
        from detector_species import agreement
        rows=[dict(subject_type='Cat',source_subject_type='Dog',confidence=.99,
                   box=[0,0,100,100],detector_model='ssdlite-coco:test'),
              dict(subject_type='Cat',confidence=.9,box=[0,0,100,100],
                   detector_model='yolo11s-cat-onnx-v1:test')]
        self.assertIsNone(agreement([0,0,100,100],rows))

    def test_motion_view_recovery_cannot_discover_an_animal(self):
        from route_motion_views import recover
        self.assertEqual(recover('absent',[],{},[],{},None,{},None,None,15,lambda:None),([],[]))

    def test_motion_view_recovery_cannot_add_to_unknown_or_unowned_source(self):
        from route_motion_views import recover
        t=dict(key='a',crop_seconds=2,review_crop_box=[0,0,100,100],subject_type='Unknown')
        route=({'seed':30,'box':t['review_crop_box'],'refinement':True},{20:{},30:{}})
        for owners in ({'a':0},{'a':None}):
            self.assertEqual(recover('absent',[t],owners,[route],{},None,{},None,None,15,lambda:None),([],[]))

    def test_motion_view_recovery_obeys_feature_packet_limit(self):
        from route_motion_views import recover
        t=dict(key='a',crop_seconds=2,review_crop_box=[0,0,100,100],subject_type='Cat')
        route=({'seed':30,'box':t['review_crop_box'],'refinement':True},{20:{},30:{}})
        def presence(raw):raise AssertionError('must not add untransferable features')
        presence.evidence={str(i):{}for i in range(256)}
        self.assertEqual(recover('absent',[t],{'a':0},[route],{},None,{},presence,None,15,lambda:None),([],[]))


if __name__=='__main__':unittest.main()
