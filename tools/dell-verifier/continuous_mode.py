"""Guarded continuous admission1.0.0,2026-12-14; no acceptance authority."""
from pathlib import Path
import time,os,stat,contextlib,datetime
from verifier_wire import decode

def continuous(cfg):return cfg.get('mode')=='continuous'

def enabled(root,cfg,expected_uid=0):
 if not continuous(cfg):return True
 try:
  p=Path(root)/'continuous-health.json';s=p.lstat();v=decode(p.read_bytes(),65536);now=time.time()
  return stat.S_ISREG(s.st_mode)and s.st_uid==expected_uid and not s.st_mode&0o022 and v['generation']==cfg['pilot_id']and v['ready']is True and 0<=now-v['utc']<90 and now<v['valid_until']
 except(OSError,ValueError,TypeError,KeyError):return False

@contextlib.contextmanager
def preparing(root):
 import fcntl
 p=Path(root)/'inputs/producer.lock'
 with p.open('a')as f:
  fcntl.flock(f,fcntl.LOCK_EX)
  try:yield
  finally:fcntl.flock(f,fcntl.LOCK_UN)

def event_file(state,cfg):
 state=Path(state)
 if not continuous(cfg):return state/'events-private.jsonl'
 folder=state/'events';folder.mkdir(exist_ok=True)
 return folder/(datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H')+'.jsonl')
