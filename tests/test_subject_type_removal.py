"""Supported Types stay separate from Blink's smart motion trigger metadata."""
import copy,json,sqlite3,unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
from identity_subject_migration import ensure_subject_types
from identity_api import Assignment,ManualCrop,NewIdentity
from identity_models import LocalModels
from identity_store import assign_identity
from catalog_store import trigger_type as catalog_trigger
from import_catalog import trigger_type as import_trigger
from pc_helper_wire import decode,encode
import test_identities

class SubjectTypeRemoval(unittest.TestCase):
    setUp = test_identities.IdentityTests.setUp

    def test_blink_trigger_preserved_without_becoming_a_subject(self):
        for function in (catalog_trigger,import_trigger):
            self.assertEqual(function({'cv_detection':['vehicle']}),'vehicle')
            self.assertEqual(function({'cv_detection':['person','vehicle']}),'person')
        for kind in ('Person','Cat','Dog','Unknown'):
            self.assertEqual(Assignment(subject_type=kind).subject_type,kind)
        for model,values in ((Assignment,{}),(ManualCrop,dict(seconds=0,x=0,y=0,width=20,height=20)),(NewIdentity,dict(name='Car'))):
            with self.assertRaises(ValueError):model(subject_type='Vehicle',**values)
        with self.assertRaises(ValueError):assign_identity(self.db,1,None,'Vehicle')
        from manual_crops import save_crop
        with patch('manual_crops.clip_frame',side_effect=AssertionError('Unsupported type must fail before decoding')):
            with self.assertRaises(ValueError):save_crop(self.db,'archive',1,0,[0,0,20,20],None,'Vehicle')

    def test_raw_detector_keeps_person_cat_dog_and_ignores_other_categories(self):
        import cv2,numpy as np
        model=LocalModels.__new__(LocalModels);model.cv2=cv2;model.torch=SimpleNamespace(inference_mode=nullcontext);model.detector_transform=lambda image:image
        model.detector=lambda images:[dict(labels=[3,4,6,8,1,17,18],scores=[.99]*7,boxes=[np.array([i*22,0,i*22+20,40]) for i in range(7)])]
        found=model.detect(np.zeros((200,200,3),dtype=np.uint8))
        self.assertEqual({d['subject_type'] for d in found},{'Person','Cat','Dog'})
        self.assertEqual(len(found),3)
        self.assertEqual(model.embedding(None,'Unused'),(None,None,0))

    def test_helper_cannot_submit_retired_type(self):
        manifest=dict(token='t',video_sha256='v',contract='test')
        observation=dict(key='one',subject_type='Dog',confidence=.9,first_seen_seconds=0,last_seen_seconds=1,detector_model='test',crop_jpeg=b'\xff\xd8test\xff\xd9',embedding=None,embedding_model=None,quality_score=0)
        packet=json.loads(encode(manifest,[observation]));decode(json.dumps(packet).encode())
        packet['observations'][0]['subject_type']='Vehicle'
        with self.assertRaises(ValueError):decode(json.dumps(packet).encode())

    def legacy(self,types,kind='Vehicle'):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close);c.execute('PRAGMA foreign_keys=ON')
        allowed=','.join(repr(t)for t in types)
        c.executescript(f'''CREATE TABLE clips(id INTEGER PRIMARY KEY,trigger_type TEXT);INSERT INTO clips VALUES(1,'vehicle');
        CREATE TABLE clip_detections(detection_id INTEGER PRIMARY KEY,catalog_id INTEGER REFERENCES clips(id),subject_type TEXT CHECK(subject_type IN ({allowed})),confirmed INTEGER,confirmed_at TEXT);
        CREATE TABLE identity_evidence(detection_id INTEGER PRIMARY KEY REFERENCES clip_detections(detection_id)ON DELETE CASCADE,subject_type TEXT,crop_jpeg BLOB);
        CREATE TABLE subject_type_samples(detection_id INTEGER PRIMARY KEY REFERENCES clip_detections(detection_id)ON DELETE CASCADE,subject_type TEXT,embedding BLOB);
        CREATE TABLE members(detection_id INTEGER REFERENCES clip_detections(detection_id),path_key TEXT);
        CREATE TABLE reviews(catalog_id INTEGER REFERENCES clips(id),reviewed_at TEXT);
        CREATE TABLE changes(n INTEGER);INSERT INTO changes VALUES(0);
        CREATE VIEW preserved_view AS SELECT * FROM clip_detections;
        CREATE TRIGGER preserved_learning_veto BEFORE UPDATE ON subject_type_samples
            BEGIN SELECT RAISE(IGNORE);END;
        CREATE TABLE other_table(value INTEGER);
        CREATE TRIGGER dependent_trigger BEFORE INSERT ON other_table BEGIN
            SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM clip_detections WHERE detection_id=NEW.value)
                THEN RAISE(ABORT,'Missing source')END;END;
        CREATE INDEX preserved_index ON clip_detections(catalog_id);
        CREATE TRIGGER preserved_trigger AFTER UPDATE ON clip_detections BEGIN UPDATE changes SET n=n+1;END;''')
        for did,t in ((5,kind),(6,'Cat')):
            c.execute('INSERT INTO clip_detections VALUES(?,1,?,1,?)',(did,t,'original review time'))
            c.execute('INSERT INTO identity_evidence VALUES(?,?,?)',(did,t,b'original photo'+bytes([did])))
            c.execute('INSERT INTO subject_type_samples VALUES(?,?,?)',(did,t,b'original vector'))
            c.execute('INSERT INTO members VALUES(?,?)',(did,'separate'+str(did)))
        c.execute("INSERT INTO reviews VALUES(1,'reviewed')");c.commit();return c

    def test_upgrade_preserves_photos_confirmations_paths_triggers_and_motion(self):
        c=self.legacy(('Person','Cat','Dog','Vehicle','Unknown'))
        before={t:c.execute('SELECT * FROM '+t).fetchall()for t in ('members','reviews','clips')}
        photos=c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence').fetchall()
        ensure_subject_types(c);ensure_subject_types(c)
        self.assertEqual(c.execute('SELECT subject_type,confirmed,confirmed_at FROM clip_detections WHERE detection_id=5').fetchone(),('Unknown',1,'original review time'))
        self.assertEqual(c.execute('SELECT subject_type FROM clip_detections WHERE detection_id=6').fetchone(),('Cat',))
        self.assertEqual(c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence').fetchall(),photos)
        for t,rows in before.items():self.assertEqual(c.execute('SELECT * FROM '+t).fetchall(),rows)
        self.assertEqual(c.execute('SELECT count(*) FROM retired_subject_types').fetchone()[0],3)
        self.assertEqual(c.execute('SELECT subject_type,embedding FROM subject_type_samples WHERE detection_id=5').fetchone(),('Unknown',b'original vector'))
        self.assertEqual(c.execute('SELECT count(*) FROM preserved_view').fetchone()[0],2)
        c.execute('INSERT INTO other_table VALUES(5)')
        with self.assertRaises(sqlite3.IntegrityError):c.execute('INSERT INTO other_table VALUES(999)')
        self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
        self.assertEqual(c.execute('PRAGMA foreign_keys').fetchone()[0],1)
        self.assertEqual(c.execute('SELECT n FROM changes').fetchone()[0],1)
        c.execute("UPDATE subject_type_samples SET embedding=X'00' WHERE detection_id=5")
        self.assertEqual(c.execute('SELECT embedding FROM subject_type_samples WHERE detection_id=5').fetchone()[0],b'original vector')
        with self.assertRaises(sqlite3.IntegrityError):c.execute("UPDATE clip_detections SET subject_type='Vehicle' WHERE detection_id=5")

    def test_three_type_schema_upgrades_directly(self):
        c=self.legacy(('Person','Cat','Dog'),kind='Dog');ensure_subject_types(c)
        c.execute("UPDATE clip_detections SET subject_type='Unknown'WHERE detection_id=5")
        self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_migration_failure_rolls_back_and_restores_foreign_keys(self):
        c=self.legacy(('Person','Cat','Dog','Vehicle','Unknown'))
        sql=c.execute("SELECT sql FROM sqlite_master WHERE name='clip_detections'").fetchone()[0]
        c.set_authorizer(lambda action,*args:sqlite3.SQLITE_DENY if action==sqlite3.SQLITE_DROP_TABLE else sqlite3.SQLITE_OK)
        with self.assertRaises(sqlite3.DatabaseError):ensure_subject_types(c)
        c.set_authorizer(None)
        self.assertEqual(c.execute("SELECT sql FROM sqlite_master WHERE name='clip_detections'").fetchone()[0],sql)
        self.assertEqual(c.execute('SELECT subject_type FROM clip_detections WHERE detection_id=5').fetchone()[0],'Vehicle')
        self.assertEqual(c.execute('PRAGMA foreign_keys').fetchone()[0],1)
        self.assertFalse(c.in_transaction)
        ensure_subject_types(c)

if __name__=='__main__':unittest.main()
