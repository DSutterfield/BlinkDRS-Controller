import unittest,io,json,signal
from unittest.mock import Mock,patch
from verifier_gateway import serve
from verifier_wire import canonical
class RotationTests(unittest.TestCase):
 def run_frames(self,frames,soft=2,hard=8):
  g=Mock();g.dispatch.return_value=dict(retained=True);reader=io.BytesIO(b''.join(canonical(dict(seq=i+1,**v))+b'\n'for i,v in enumerate(frames)));writer=io.BytesIO()
  with patch('verifier_gateway.signal.alarm',create=True):serve(g,reader,writer,soft,hard)
  return g,[json.loads(v)for v in writer.getvalue().splitlines()]
 def test_transfer_heartbeat_and_submission_finish_before_rotation(self):
  g,rows=self.run_frames([dict(op='claim'),dict(op='blob'),dict(op='heartbeat'),dict(op='submit'),dict(op='claim')]);self.assertEqual(g.dispatch.call_count,4);self.assertTrue(all(v['ok']for v in rows));self.assertEqual(rows[-1]['value'],dict(job=None,rotate_connection=True));g.pulse.assert_called_once_with('claim')
 def test_hard_budget_still_closes_non_claiming_connection(self):
  g,rows=self.run_frames([dict(op='health')for _ in range(9)]);self.assertEqual(len(rows),8);g.pulse.assert_not_called()
 def test_claim_before_soft_limit_still_dispatches_normally(self):
  g,rows=self.run_frames([dict(op='claim')]);g.dispatch.assert_called_once();self.assertEqual(rows[0]['value'],dict(retained=True));g.pulse.assert_not_called()
