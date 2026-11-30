import asyncio,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from recording_input import RecordingInput

class Sink:
 def __init__(self):self.data=bytearray();self.closed=False
 def write(self,b):self.data.extend(b)
 async def drain(self):await asyncio.sleep(0)
 def close(self):self.closed=True

class InputTests(unittest.IsolatedAsyncioTestCase):
 async def exercise(self,handler,*,limit=.5):
  self.server=await asyncio.start_server(handler,'127.0.0.1',0);self.addAsyncCleanup(self.server.wait_closed);self.addCleanup(self.server.close);self.sink=Sink();self.feed=RecordingInput('tcp://127.0.0.1:'+str(self.server.sockets[0].getsockname()[1]),self.sink,asyncio.get_running_loop().time(),report_after=.05,stall_limit=limit);self.feed.start();self.addAsyncCleanup(self.feed.close);return self.feed
 async def test_recovered_stall_preserves_bytes_once_in_order(self):
  async def send(r,w):
   w.write(b'prefix');await w.drain();await asyncio.sleep(.3);w.write(b'suffix');await w.drain();w.close()
  f=await self.exercise(send);await f.task
  self.assertEqual(self.sink.data,b'prefixsuffix');s=f.snapshot();self.assertEqual(s['gap_count'],1);self.assertTrue(s['gaps'][0]['recovered']);self.assertEqual(f.reason,'stream_ended');self.assertTrue(self.sink.closed)
 async def test_stop_cancels_silent_read_promptly(self):
  async def silent(r,w):
   try:await r.read()
   finally:w.close()
  f=await self.exercise(silent);await asyncio.sleep(.3);start=asyncio.get_running_loop().time();await f.close();self.assertLess(asyncio.get_running_loop().time()-start,.2);self.assertTrue(self.sink.closed);self.assertEqual(f.snapshot()['gap_count'],1)
 async def test_starvation_has_distinct_reason_and_bound(self):
  async def silent(r,w):
   try:await r.read()
   finally:w.close()
  f=await self.exercise(silent,limit=.25);await asyncio.wait_for(f.task,1);self.assertEqual(f.reason,'delivery_timeout');self.assertFalse(f.snapshot()['gaps'][0]['recovered'])
 async def test_real_eof_is_not_timeout(self):
  async def send(r,w):w.write(b'complete');await w.drain();w.close()
  f=await self.exercise(send);await f.task;self.assertEqual(f.reason,'stream_ended');self.assertEqual(f.snapshot()['gap_count'],0)
 async def test_diagnostic_memory_is_bounded(self):
  f=RecordingInput('tcp://127.0.0.1:1',Sink(),0,report_after=1)
  for i in range(200):f.last_payload=i*3;f.idle_anchor=i*3;f._observe_gap(i*3+2,True)
  self.assertEqual(f.gap_count,200);self.assertEqual(len(f.gaps),128);self.assertTrue(f.snapshot()['gap_details_truncated'])
 async def test_remote_urls_are_rejected(self):
  for url in('https://example.test/video','tcp://192.0.2.1:100','tcp://user:pass@127.0.0.1:100','tcp://127.0.0.1:100?x=y'):
   with self.assertRaises(ValueError):RecordingInput(url,Sink(),0)
 async def test_blocked_recorder_is_bounded_and_not_an_upstream_gap(self):
  async def send(r,w):
   w.write(b'x');await w.drain()
   try:await r.read()
   finally:w.close()
  f=await self.exercise(send,limit=.25)
  async def blocked():await asyncio.Event().wait()
  self.sink.drain=blocked
  await asyncio.wait_for(f.task,1);self.assertEqual(f.reason,'recorder_backpressure');self.assertEqual(f.snapshot()['gap_count'],0)
 async def test_stop_cancels_blocked_recorder_drain(self):
  async def send(r,w):
   w.write(b'x');await w.drain()
   try:await r.read()
   finally:w.close()
  f=await self.exercise(send)
  async def blocked():await asyncio.Event().wait()
  self.sink.drain=blocked
  for _ in range(50):
   if f.draining is not None:break
   await asyncio.sleep(.01)
  self.assertIsNotNone(f.draining);start=asyncio.get_running_loop().time();await f.close();self.assertLess(asyncio.get_running_loop().time()-start,.2)

if __name__=='__main__':unittest.main(verbosity=2)
