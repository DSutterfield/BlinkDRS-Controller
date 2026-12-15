"""Private profiler lease1.0.0: bounded retries, cached grants, strict expiry."""
from pathlib import Path
import time,math
from json_atomic import read_helper_status
class Lease:
 def __init__(self,path,purpose,interval=1.):self.path=Path(path);self.purpose=purpose;self.interval=interval;self.last=None;self.next_read=0.
 def check(self):
  if self.last is None or time.monotonic()>=self.next_read:
   value,error=read_helper_status(self.path,retry_seconds=2. if self.last is None else .5);self.next_read=time.monotonic()+self.interval
   if value is not None:
    assert value.get('purpose')==self.purpose,'Unexpected private-run owner'
    end=value.get('expires_utc');assert type(end)in(int,float)and math.isfinite(end),'Invalid private-run expiry';self.last=value
   elif self.last is None:raise OSError('No readable verified private-run lease: '+str(error))
  assert self.last is not None and time.time()<self.last['expires_utc'],'Owned private-run lease expired'
  return dict(self.last)
