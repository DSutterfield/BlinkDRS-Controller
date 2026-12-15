"""Retry transient Windows metadata sharing conflicts 1.1.2, 2026-12-08."""
from pathlib import Path
import os,json,time,uuid
def atomic_json(path,data,*,retry_seconds=5):
 path=Path(path);stage=path.with_name(path.name+'.'+uuid.uuid4().hex+'.partial')
 try:
  stage.write_text(json.dumps(data,indent=2),encoding='utf-8')
  deadline=time.monotonic()+retry_seconds
  while True:
   try:os.replace(stage,path);return
   except PermissionError as exc:
    if os.name!='nt'or getattr(exc,'winerror',None)not in(5,32,33)or time.monotonic()>=deadline:raise
    time.sleep(.05)
 finally:
  try:stage.unlink()
  except FileNotFoundError:pass


def read_helper_status(path, *, retry_seconds=.5):
 """Telemetry only: unreadable status must never stop a healthy process.

 Returns (data, error). Callers retain the last actual payload on error and
 mark it stale; safety configuration/qualification reads remain strict.
 """
 deadline=time.monotonic()+retry_seconds
 while True:
  try:
   value=json.loads(Path(path).read_text(encoding='utf-8-sig'))
   if not isinstance(value,dict):raise ValueError('Helper status is not an object')
   return value,None
  except (OSError,ValueError)as exc:
   if time.monotonic()>=deadline:
    return None,dict(kind=type(exc).__name__,errno=getattr(exc,'errno',None))
   time.sleep(.05)
