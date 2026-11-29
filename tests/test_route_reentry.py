import copy
import unittest
from types import SimpleNamespace
from hashlib import sha256
from cat_vector_tracker import follow
from route_fragment_attach import reconnect_edges


def track(key,at,x=1,kind='Dog'):
    box=[x,30,x+20,55]
    return dict(key=key,subject_type=kind,first_seen_seconds=at,last_seen_seconds=at,
                crop_seconds=at,first_box=box,box=box,review_crop_box=box,crop_jpeg=key.encode())


class BirthFootprints(unittest.TestCase):
    def test_alternate_views_do_not_exhaust_conserved_path_budget(self):
        native=[];detections=[]
        for x in (0,200,400):
            t=track(str(x),0,x+10,'Cat');t.update(first_box=[x+10,10,x+90,90],box=[x+10,10,x+90,90],review_crop_box=[x+10,10,x+90,90]);native.append(t)
            for box in ([x,0,x+100,100],[x+5,0,x+95,100]):detections.append(dict(subject_type='Cat',box=box,confidence=.9,fresh=True))
        paths,audit=follow(dict(fps=10,rows={0:detections,1:detections}),native,native=native,allow_parts=True,max_gap=2.25,saved_anchors=True,weak_locations=True)
        self.assertNotIn('abstained',audit)
        self.assertEqual(len(paths),3)

    def test_five_distinct_animals_still_exceed_joint_budget(self):
        native=[track(str(x),0,x,'Cat')for x in (0,200,400,600,800)]
        detections=[dict(subject_type='Cat',box=t['box'],confidence=.9,fresh=True)for t in native]
        paths,audit=follow(dict(fps=10,rows={0:detections,1:detections}),native,native=native,allow_parts=True,max_gap=2.25,saved_anchors=True,weak_locations=True)
        self.assertEqual(paths,[])
        self.assertEqual(audit['abstained'],'too many competing Cat paths')


class EdgeReentry(unittest.TestCase):
    def scene(self):
        rows=[track('a0',0),track('a1',.6),track('b0',6),track('b1',6.8,100),track('c0',0,500),track('c1',6.8,500)]
        owners={t['key']:i//2 for i,t in enumerate(rows)};features={}
        for i,t in enumerate(rows):
            vector=([1.,0.,0.]if i%2==0 else[.99,.1,0.])if i<4 else[0.,0.,1.]
            features[sha256(t['crop_jpeg']).hexdigest()]=dict(embedding=vector,embedding_model='dinov2-small-cls-v1:test',quality_score=1.)
        def presence(jpeg):return dict(person_veto=False,quality_score=1.,type_ranks=[dict(subject_type='Dog',score=.95,independent_similarities=[.95,.9]),dict(subject_type='Cat',score=.1,independent_similarities=[.1]),dict(subject_type='Person',score=.01,independent_similarities=[.01])])
        presence.evidence=features
        return rows,owners,presence

    def test_clear_reentry_joins_only_the_unique_established_animal(self):
        rows,owners,presence=self.scene();before=copy.deepcopy(rows)
        joined,audit=reconnect_edges(rows,owners,10,presence,(1000,1000))
        self.assertEqual([joined[t['key']]for t in rows[:4]],[0]*4)
        self.assertEqual([joined[t['key']]for t in rows[4:]],[2]*2)
        self.assertEqual(len(audit),1)
        self.assertEqual(rows,before)

    def test_different_edge_and_overlapping_time_cannot_join(self):
        rows,owners,presence=self.scene();rows[2].update(first_box=[979,30,999,55],box=[979,30,999,55],review_crop_box=[979,30,999,55])
        self.assertEqual(reconnect_edges(rows,owners,10,presence,(1000,1000)),(owners,[]))
        rows,owners,presence=self.scene();rows[1]['last_seen_seconds']=7
        self.assertEqual(reconnect_edges(rows,owners,10,presence,(1000,1000)),(owners,[]))

    def test_lookalike_competitor_vetoes_reentry(self):
        rows,owners,presence=self.scene()
        for t in rows[4:]:presence.evidence[sha256(t['crop_jpeg']).hexdigest()]['embedding']=[1.,0.,0.]
        self.assertEqual(reconnect_edges(rows,owners,10,presence,(1000,1000)),(owners,[]))

    def test_confirmed_crop_and_weak_picture_cannot_supply_join(self):
        rows,owners,presence=self.scene();rows[0]['confirmed']=True
        self.assertEqual(reconnect_edges(rows,owners,10,presence,(1000,1000)),(owners,[]))
        rows,owners,presence=self.scene()
        for t in rows[:4]:presence.evidence[sha256(t['crop_jpeg']).hexdigest()]['quality_score']=.1
        self.assertEqual(reconnect_edges(rows,owners,10,presence,(1000,1000)),(owners,[]))


class FreshBodyFallback(unittest.TestCase):
    def fixtures(self, separated=False):
        rows=[track('a0',0,1),track('a1',1,10),track('lost',2,20)]
        if separated:
            rows[2]=track('lost',1,500)
        base=dict(source_paths={'a0':[0],'a1':[0],'lost':[]},observed_paths={0:{0:[1,30,21,55],10:[10,30,30,55]}},reservations=[])
        direct=dict(source_paths={'a0':[1],'a1':[1],'lost':[1]},observed_paths={1:{0:[1,30,21,55],10:[10,30,30,55],20:[20,30,40,55]}},reservations=[])
        return rows,base,direct

    def test_independent_fresh_body_chain_can_recover_unassigned_source(self):
        from animal_vector_links import groups
        from unittest.mock import patch
        rows,base,direct=self.fixtures()
        primary=[dict(keys=['a0','a1'],fresh_frames=[0,5,10],path_id=0)]
        extension=[dict(keys=['a0','a1','lost'],fresh_frames=[0,5,10,15,20],path_id=1)]
        with patch('animal_vector_links._groups',side_effect=[(primary,base),(extension,direct),([],dict(source_paths={},observed_paths={},reservations=[]))]):
            accepted,audit=groups(dict(fps=10,proposals=[]),rows,velocity_hints={(0,(1,30,21,55)):[0,0]})
        self.assertEqual({frozenset(g['keys'])for g in accepted},{frozenset(('a0','a1','lost'))})
        self.assertEqual(len(audit['fresh_body_fallback_groups']),1)

    def test_fresh_body_chain_cannot_merge_simultaneously_separated_sources(self):
        from animal_vector_links import groups
        from unittest.mock import patch
        rows,base,direct=self.fixtures(separated=True)
        primary=[dict(keys=['a0','a1'],fresh_frames=[0,5,10],path_id=0)]
        extension=[dict(keys=['a0','a1','lost'],fresh_frames=[0,5,10,15,20],path_id=1)]
        with patch('animal_vector_links._groups',side_effect=[(primary,base),(extension,direct),([],dict(source_paths={},observed_paths={},reservations=[]))]):
            accepted,_=groups(dict(fps=10,proposals=[]),rows,velocity_hints={(0,(1,30,21,55)):[0,0]})
        self.assertEqual({frozenset(g['keys'])for g in accepted},{frozenset(('a0','a1'))})

    def test_fallback_cannot_detach_sibling_from_established_path(self):
        from animal_vector_links import groups
        from unittest.mock import patch
        rows,base,direct=self.fixtures();rows.append(track('sibling',3,30));base['source_paths']['sibling']=[0]
        primary=[dict(keys=['a0','a1','sibling'],fresh_frames=[0,5,10],path_id=0)]
        extension=[dict(keys=['a0','a1','lost'],fresh_frames=[0,5,10,15,20],path_id=1)]
        with patch('animal_vector_links._groups',side_effect=[(primary,base),(extension,direct),([],dict(source_paths={},observed_paths={},reservations=[]))]):
            accepted,_=groups(dict(fps=10,proposals=[]),rows,velocity_hints={(0,(1,30,21,55)):[0,0]})
        self.assertEqual({frozenset(g['keys'])for g in accepted},{frozenset(('a0','a1','sibling'))})


if __name__=='__main__':unittest.main(verbosity=2)
