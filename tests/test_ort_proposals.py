import unittest,tempfile,json,hashlib
from pathlib import Path
from unittest.mock import patch
import ort_proposals as o

class RuntimePins(unittest.TestCase):
 def fixture(self,folder,files=None):
  folder=Path(folder);(folder/'onnxruntime').mkdir();f=folder/'onnxruntime/test.py';f.write_text('pass')
  data=dict(version='1.23.2',files=files or {'onnxruntime/test.py':hashlib.sha256(f.read_bytes()).hexdigest()})
  raw=json.dumps(data).encode();(folder/'blink-runtime-manifest.json').write_bytes(raw)
  return folder,hashlib.sha256(raw).hexdigest()
 def test_exact_files_pass_and_modified_file_rejected(self):
  with tempfile.TemporaryDirectory()as temp:
   root,pin=self.fixture(temp)
   with patch.object(o,'MANIFEST_SHA256',pin):
    self.assertEqual(o.verify_vendor(root),root.resolve())
    (root/'onnxruntime/test.py').write_text('changed')
    with self.assertRaisesRegex(ValueError,'file fingerprint'):o.verify_vendor(root)
 def test_unexpected_shadowing_file_rejected(self):
  with tempfile.TemporaryDirectory()as temp:
   root,pin=self.fixture(temp);(root/'numpy.py').write_text('pass')
   with patch.object(o,'MANIFEST_SHA256',pin),self.assertRaisesRegex(ValueError,'Unexpected'):o.verify_vendor(root)
 def test_manifest_change_and_parent_escape_rejected(self):
  with tempfile.TemporaryDirectory()as temp:
   root,pin=self.fixture(temp,{'../outside':'0'*64})
   with patch.object(o,'MANIFEST_SHA256',pin),self.assertRaisesRegex(ValueError,'file fingerprint'):o.verify_vendor(root)
   with patch.object(o,'MANIFEST_SHA256','0'*64),self.assertRaisesRegex(ValueError,'manifest fingerprint'):o.verify_vendor(root)
