from pathlib import Path
import sys,unittest,time,tempfile,importlib.util,json,threading
P=Path(__file__).parent;RUNTIME=Path(__import__('os').environ.get('BLINK_TEST_RUNTIME',str(Path.home()/'AppData/Local/BlinkDRS/PCHelper/versions/1.0.0')));sys.path.insert(0,str(P.parent));sys.path.insert(0,str(RUNTIME/'source'))
from claim_priority import claims_waiting,refresh_ticket
class PriorityTests(unittest.TestCase):
 def test_stale_future_and_invalid_tickets_cannot_block(self):
  with tempfile.TemporaryDirectory(dir=P)as d:
   p=Path(d)/'1.json'
   for v in ({'utc':94},{'utc':101},{'utc':'bad'},{}):
    p.write_text(json.dumps(v));self.assertFalse(claims_waiting(d,100))
   refresh_ticket(p,100);self.assertTrue(claims_waiting(d,100));self.assertFalse(claims_waiting(d,106))
 def test_queued_claims_get_priority_after_initial_handoff_expires(self):
  with tempfile.TemporaryDirectory(dir=P)as folder:
   root=Path(folder);(root/'data').mkdir();(root/'transport').mkdir();(root/'config.json').write_text('{"enabled":true}')
   (root/'transport/connection.json').write_text(json.dumps(dict(host=root.name,username='test')))
   (root/'pilot-install.json').write_text(json.dumps(dict(runtime=str(RUNTIME))))
   (root/'analyzer_wrapper.py').write_bytes((P.parent/'analyzer_wrapper.py').read_bytes())
   spec=importlib.util.spec_from_file_location('priority_wrapper',root/'analyzer_wrapper.py');module=importlib.util.module_from_spec(spec)
   import pc_helper_background as helper
   original=(helper.Transport,helper.route_environment,helper.atomic_json)
   try:
    spec.loader.exec_module(module);active=[];order=[]
    # Separate synthetic PIDs model the actual separate worker processes.
    claim_tickets=root/'data/claim-tickets';claim_tickets.mkdir()
    def worker(action,label,duration):
     with module.validation_gate(dict(action=action)):
      active.append(label);self.assertEqual(len(active),1);order.append(label)
      if label=='first-claim':
       # A second waiting claim remains visible beyond the initial 2s marker.
       refresh_ticket(claim_tickets/'second.json');time.sleep(duration)
      elif label=='second-claim':(claim_tickets/'second.json').unlink()
      active.pop()
    with module.validation_gate(dict(action='commit')):
     refresh_ticket(claim_tickets/'first.json')
     commit=threading.Thread(target=worker,args=('commit','commit',0));commit.start()
     # The first claim has no valid advisory handoff but does have a ticket.
     def first():
      with module.validation_gate(dict(action='claim')):
       active.append('first');self.assertEqual(len(active),1);order.append('first-claim');(claim_tickets/'first.json').unlink();refresh_ticket(claim_tickets/'second.json');time.sleep(.3);active.pop()
     c1=threading.Thread(target=first);c1.start();time.sleep(.05)
    c1.join(3)
    c2=threading.Thread(target=worker,args=('claim','second-claim',0));c2.start();c2.join(3);commit.join(3)
    self.assertFalse(commit.is_alive());self.assertEqual(order,['first-claim','second-claim','commit']);self.assertFalse(claims_waiting(claim_tickets))
   finally:helper.Transport,helper.route_environment,helper.atomic_json=original
if __name__=='__main__':unittest.main()
