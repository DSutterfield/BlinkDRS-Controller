import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
import test_identities
from identity_store import assign_identity, get_clip_identities, connect, remove_detection
from identity_analysis import publish_detections, pending_type_corrections, rebuild_reference
from subject_type_learning import pending, save_reference, load_references
from identity_worker import analyze_video


class Learning(unittest.TestCase):
    setUp = test_identities.IdentityTests.setUp

    def evidence(self, clip, kind='Unknown'):
        publish_detections(self.db,clip,str(clip),[dict(key='frame',subject_type=kind,
            confidence=.9,first_seen_seconds=0,last_seen_seconds=1,detector_model='test',
            crop_jpeg=('image'+str(clip)).encode(),embedding=None,embedding_model=None,quality_score=0)])
        return get_clip_identities(self.db,clip)[0]['detection_id']

    def test_save_unknown_type_learns_without_name_and_rechecks_later_edits(self):
        did=self.evidence(1)
        self.assertEqual(pending(self.db,'visual'),[])
        assign_identity(self.db,1,None,'Dog',did)
        item=pending(self.db,'visual')[0]
        self.assertEqual(item['subject_type'],'Dog')
        self.assertEqual(pending_type_corrections(self.db)[0]['detection_id'],did)
        rebuild_reference(self.db,pending_type_corrections(self.db)[0],[1,0],'visual',.8)
        save_reference(self.db,item,[1,0],'visual',.8)
        save_reference(self.db,item,[1,0],'visual',.8)
        self.assertEqual(len(load_references(self.db,'visual',2)),1)
        self.assertEqual(load_references(self.db,'visual',1),[])
        assign_identity(self.db,1,None,'Cat',did)
        self.assertEqual(load_references(self.db,'visual',2),[])
        save_reference(self.db,item,[1,0],'visual',.8)  # Stale worker result cannot undo edit.
        self.assertEqual(pending(self.db,'visual')[0]['subject_type'],'Cat')
        with connect(self.db) as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM identity_samples').fetchone()[0],0)
        remove_detection(self.db,1,did)
        with connect(self.db) as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM subject_type_samples').fetchone()[0],0)

    def test_low_quality_processed_once_model_changes_requeue(self):
        did=self.evidence(1);assign_identity(self.db,1,None,'Dog',did)
        save_reference(self.db,pending(self.db,'visual')[0],None,'visual',0)
        self.assertEqual(pending(self.db,'visual'),[])
        self.assertEqual(load_references(self.db,'visual',2),[])
        self.assertEqual(len(pending(self.db,'new-model')),1)


if __name__=='__main__':unittest.main()
