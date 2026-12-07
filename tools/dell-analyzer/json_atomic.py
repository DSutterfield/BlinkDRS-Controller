"""Retry transient Windows metadata sharing conflicts 1.1.1, 2026-12-06."""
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
