import os
from unittest.mock import patch,Mock
from types import SimpleNamespace
from tests.test_working_identity import WorkingIdentityTests
from identity_analysis import publish_detections
from identity_store import assign_identity,get_clip_identities,connect

class CatPathTests(WorkingIdentityTests):
    def test_confirm_unknown_cat_path_is_terminal_not_a_named_sample(self):
        obs=[dict(self.track('a',0,True),subject_type='Cat'),
             dict(self.track('b',1,True),subject_type='Cat'),self.track('other',.5)]
        with patch('cat_review_evidence.recommend',return_value=None):
            publish_detections(self.db,1,'test',obs)
        labels=get_clip_identities(self.db,1)
        self.assertEqual(labels[0]['path_key'],labels[1]['path_key'])
        labels=assign_identity(self.db,1,None,'Cat',labels[0]['detection_id'],labels[0]['path_key'])
        self.assertTrue(all(r['confirmed'] and not r['review_required'] and r['identity_id'] is None for r in labels[:2]))
        self.assertFalse(labels[2]['confirmed'])
        self.assertTrue(labels[2]['review_required'])
        with connect(self.db) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM identity_samples').fetchone()[0],0)
        with patch('cat_review_evidence.recommend',side_effect=AssertionError('confirmed Unknown Cat rescored')):
            publish_detections(self.db,1,'test',obs,zoom=Mock(side_effect=AssertionError('confirmed Unknown Cat zoomed')))
        retried=get_clip_identities(self.db,1)
        self.assertEqual(retried[:2],labels[:2])
        self.assertFalse(retried[2]['confirmed'])
        self.assertTrue(retried[2]['review_required'])

    def test_cat_probable_acceptance_stops_path_and_retry(self):
        with connect(self.db) as c:
            c.execute("INSERT INTO identities(identity_id,name,subject_type) VALUES(3,'Lola','Cat')")
        obs=[dict(self.track('a',0,True),subject_type='Cat'),dict(self.track('b',1,True),subject_type='Cat')]
        p=dict(suggested_identity_id=3,suggested_name='Lola',suggestion_tier='probable')
        with patch('cat_review_evidence.recommend',return_value=p) as score:
            publish_detections(self.db,1,'test',obs)
            self.assertEqual(score.call_count,1)
        labels=get_clip_identities(self.db,1)
        self.assertTrue(all(r['name']=='Lola' and not r['review_required'] for r in labels))
        with patch('cat_review_evidence.recommend',side_effect=AssertionError('accepted Cat rescored')):
            publish_detections(self.db,1,'test',obs)

    def test_species_partition_never_borrows_other_species(self):
        from crossing_tracker import annotate
        obs=[dict(key='cat',subject_type='Cat'),dict(key='dog',subject_type='Dog')]
        with patch.dict(os.environ,{'BLINK_CROSSING_TRACKER':'1'}),patch('crossing_tracker.annotate_species',side_effect=lambda p,t,m,s,c:t) as run,patch('cat_vector_tracker.annotate',side_effect=lambda p,t,m,c:t) as cats:
            self.assertEqual(annotate('offline',obs,None),obs)
            self.assertEqual([call.args[3] for call in run.call_args_list],['Dog'])
            cats.assert_called_once_with('offline',obs,None,None)

    def test_cat_zoom_acceptance_stops_the_rest_of_the_path_and_retry(self):
        with connect(self.db) as c:
            c.execute("INSERT INTO identities(identity_id,name,subject_type) VALUES(3,'Lola','Cat')")
        obs=[dict(self.track('a',0,True),subject_type='Cat'),dict(self.track('b',1,True),subject_type='Cat')]
        p=dict(suggested_identity_id=3,suggested_name='Lola',suggestion_tier='possible')
        zoom=Mock(side_effect=lambda item:dict(item,embedding=[0.,1.]+[0.]*382))
        with patch('cat_review_evidence.recommend',side_effect=[p,dict(p,suggestion_tier='probable')]) as rank:
            publish_detections(self.db,1,'test',obs,zoom=zoom)
            self.assertEqual(rank.call_count,2)
            zoom.assert_called_once()
        self.assertTrue(all(r['name']=='Lola' and not r['review_required'] for r in get_clip_identities(self.db,1)))
        with patch('cat_review_evidence.recommend',side_effect=AssertionError('accepted Cat rescored')):
            publish_detections(self.db,1,'test',obs,zoom=zoom)
        zoom.assert_called_once()
