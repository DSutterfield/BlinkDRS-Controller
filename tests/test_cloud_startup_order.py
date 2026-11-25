import ast,asyncio,unittest
from pathlib import Path
from types import SimpleNamespace
source=Path(__file__).resolve().parents[1]/'blink_dvr.py'
tree=ast.parse(source.read_text());func=next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef)and n.name=='wait_api_started')
scope={'asyncio':asyncio};exec(compile(ast.Module(body=[func],type_ignores=[]),str(source),'exec'),scope);wait=scope['wait_api_started']
class StartupTests(unittest.IsolatedAsyncioTestCase):
 async def test_recovery_finishes_before_poll_can_hold_lock(self):
  c=SimpleNamespace(api_server=None);lock=asyncio.Lock();order=[]
  async def api():
   await asyncio.sleep(.05);c.api_server=SimpleNamespace(started=False)
   async with lock:order.append('recovery');await asyncio.sleep(.05)
   c.api_server.started=True;await asyncio.sleep(.3)
  task=asyncio.create_task(api());await wait(c,task,2)
  async with lock:order.append('poll');self.assertTrue(c.api_server.started)
  self.assertEqual(order,['recovery','poll']);await task
 async def test_failed_start_prevents_poll(self):
  async def fail():raise ValueError('startup failed')
  with self.assertRaisesRegex(ValueError,'startup failed'):await wait(SimpleNamespace(api_server=None),asyncio.create_task(fail()),2)
 async def test_early_exit_prevents_poll(self):
  async def end():return
  with self.assertRaisesRegex(RuntimeError,'exited'):await wait(SimpleNamespace(api_server=None),asyncio.create_task(end()),2)
 async def test_timeout(self):
  task=asyncio.create_task(asyncio.sleep(.3))
  with self.assertRaises(TimeoutError):await wait(SimpleNamespace(api_server=None),task,.06)
  await task
if __name__=='__main__':unittest.main(verbosity=2)
