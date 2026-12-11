import unittest,sqlite3,os,tempfile,json
from pathlib import Path
from unittest.mock import patch
from pc_helper_snapshot import bounded_type_ids

class BoundedReferenceTests(unittest.TestCase):
 def setUp(self):
  env=patch.dict(os.environ);env.start();self.addCleanup(env.stop)
  self.c=sqlite3.connect(':memory:');self.addCleanup(self.c.close)
  self.c.executescript('''CREATE TABLE clip_detections(detection_id INTEGER PRIMARY KEY,catalog_id,confirmed,subject_type);
 CREATE TABLE subject_type_samples(detection_id PRIMARY KEY,subject_type,embedding,model_version,quality_score);
 CREATE TABLE evaluation_excluded_clips(catalog_id);CREATE TABLE subject_analysis_exclusions(detection_id);''')
 def row(self,did,kind='Dog',model='m',embedding='[1,0]',quality=1.,cid=2,confirmed=1):
  self.c.execute('INSERT INTO clip_detections VALUES(?,?,?,?)',(did,cid,confirmed,kind));self.c.execute('INSERT INTO subject_type_samples VALUES(?,?,?,?,?)',(did,kind,embedding,model,quality))
 def selected(self,ids=None,reviewed=()):
  if ids is None:ids=[r[0]for r in self.c.execute('SELECT detection_id FROM clip_detections ORDER BY detection_id')]
  with patch('pc_helper_inputs._review_asset',return_value=('asset',reviewed)):return bounded_type_ids(self.c,1,ids)
 def test_per_model_per_kind_caps_preserve_sql_slots_before_vector_parsing(self):
  for model,base in(('a',0),('b',10000)):
   for kind,offset,cap in(('Dog',0,128),('Person',1000,128),('Cat',2000,2048)):
    for i in range(cap+2):self.row(base+offset+i+1,kind,model,embedding='bad json'if i==cap+1 else'[1,0]')
  result=set(self.selected())
  for base in(0,10000):
   for offset,cap in((0,128),(1000,128),(2000,2048)):
    self.assertNotIn(base+offset+1,result);self.assertNotIn(base+offset+2,result)
    self.assertIn(base+offset+cap+2,result);self.assertEqual(sum(base+offset<r<=base+offset+cap+2 for r in result),cap)
 def test_old_review_asset_and_own_rows_retained_without_adding_forbidden_ids(self):
  for i in range(1,132):self.row(i)
  self.row(200,cid=1,confirmed=0,quality=0.,embedding=None)
  self.assertIn(1,self.selected(reviewed=[{'detection_id':1}]))
  self.assertIn(200,self.selected());self.assertNotIn(1,self.selected())
  self.assertEqual(self.selected([130,129],reviewed=[{'detection_id':1},{'detection_id':999}]),[130,129])
 def test_fresh_review_quality_and_exclusion_changes_reselect(self):
  for i in range(1,131):self.row(i)
  self.assertNotIn(2,self.selected());self.c.execute('UPDATE subject_type_samples SET quality_score=.1 WHERE detection_id=130')
  self.assertIn(2,self.selected());self.assertNotIn(130,self.selected())
  self.c.execute('INSERT INTO subject_analysis_exclusions VALUES(129)');self.assertIn(1,self.selected());self.assertNotIn(129,self.selected())
  self.c.execute('UPDATE clip_detections SET confirmed=0 WHERE detection_id=128');self.assertNotIn(128,self.selected())
  self.c.execute('INSERT INTO evaluation_excluded_clips VALUES(2)');self.assertEqual(self.selected(),[])
 def test_only_trusted_boolean_config_can_enable_bounded_copy(self):
  from pc_helper_bridge import dispatch
  with tempfile.TemporaryDirectory()as folder,patch.object(Path,'resolve',lambda path:path):
   root=Path(folder);(root/'claims-paused').write_text('test')
   cfg=dict(enabled=True,production=True,db='/home/dan/BlinkDVR/blink_catalog.db',archive='/home/dan/BlinkDVR')
   for value in(True,False,None,1,'1'):
    cfg['bounded_reference_export']=value;(root/'config.json').write_text(json.dumps(cfg))
    if type(value)is bool:
     self.assertIsNone(dispatch(root,dict(action='claim',bounded_reference_export=not value)))
     self.assertEqual(os.environ['BLINK_BOUNDED_TYPE_EXPORT'],'1'if value else'0')
    else:self.assertRaises(ValueError,dispatch,root,dict(action='claim'))
   cfg.pop('bounded_reference_export');(root/'config.json').write_text(json.dumps(cfg))
   dispatch(root,dict(action='claim',bounded_reference_export=True));self.assertEqual(os.environ['BLINK_BOUNDED_TYPE_EXPORT'],'0')

if __name__=='__main__':unittest.main()
