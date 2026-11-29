import unittest,tempfile,subprocess
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from portable_video import selection_available,_selection_available
class Capabilities(unittest.TestCase):
 def setUp(self):_selection_available.cache_clear()
 def test_capabilities_are_bound_to_renderer_file_and_reused(self):
  with tempfile.TemporaryDirectory()as d:
   p=Path(d)/'renderer';p.write_bytes(b'one')
   with patch('portable_video.subprocess.run',return_value=NS(returncode=0,stdout=' .. select V->N Select video frames\n'))as run:
    self.assertTrue(selection_available(p));self.assertTrue(selection_available(p));self.assertEqual(run.call_count,1)
    p.write_bytes(b'changed-longer');run.return_value=NS(returncode=0,stdout=' .. scale V->V Scale\n');self.assertFalse(selection_available(p));self.assertEqual(run.call_count,2)
 def test_failed_or_unavailable_probe_uses_legacy_rendering(self):
  with tempfile.TemporaryDirectory()as d:
   p=Path(d)/'renderer';p.write_bytes(b'one')
   for failure in(OSError('unavailable'),subprocess.TimeoutExpired('renderer',5)):
    _selection_available.cache_clear()
    with patch('portable_video.subprocess.run',side_effect=failure):self.assertFalse(selection_available(p))
   self.assertFalse(selection_available(Path(d)/'missing'))
