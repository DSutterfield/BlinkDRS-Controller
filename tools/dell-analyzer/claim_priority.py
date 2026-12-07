"""Dell claim scheduling 1.1.3, 2026-12-07; one shared Pi action at a time."""
import json,time,os
from pathlib import Path
from json_atomic import atomic_json

def refresh_ticket(path,now=None):
    now=time.time()if now is None else now
    path=Path(path);path.parent.mkdir(exist_ok=True)
    atomic_json(path,dict(utc=now,pid=os.getpid()))

def claims_waiting(folder,now=None):
    now=time.time()if now is None else now
    for p in Path(folder).glob('*.json'):
        try:
            age=now-float(json.loads(p.read_text())['utc'])
            if 0<=age<=5:return True
        except(OSError,ValueError,TypeError,KeyError):continue
    return False
