"""Retain completed Dell packets during controller pauses, transport1.1.3,2026-12-13."""
import json,time
from urllib.request import urlopen

def controller_idle(host):
 try:
  with urlopen('http://'+host+':8000/api/v1/liveview/status',timeout=3)as r:live=json.load(r)
  with urlopen('http://'+host+':8000/api/v1/liveview/recording',timeout=3)as r:recording=json.load(r)
  return live.get('active')is False and recording.get('state')in('idle','saved')
 except (OSError,ValueError,KeyError):return False

def completed_command(request,invoke,idle,checkpoint,progress=lambda phase:None,sleep=time.sleep,clock=time.monotonic,can_retry_scoring=lambda:False):
 """Retry only Paused commits; preserve other errors and exact RPC bytes.

 invoke owns/releases the Pi gate for each RPC. Heartbeats run independently;
 HTTP polling and waiting never hold that gate or a catalog connection.
 """
 paused_seconds=0.;pauses=0
 while True:
  checkpoint();result=invoke()
  try:response=json.loads(result.stdout)
  except (ValueError,TypeError):return result,pauses,paused_seconds
  if request is None or request['action']!='commit':return result,pauses,paused_seconds
  if response.get('ok')is True and isinstance(response.get('result'),dict)and response['result'].get('status')=='retry_verification':
   if not can_retry_scoring():return result,pauses,paused_seconds
   delay=response['result'].get('retry_after',10)
   if type(delay)is not int or not 1<=delay<=10:delay=10
   progress('waiting_for_verifier')
   for _ in range(delay):checkpoint();sleep(1)
   checkpoint();progress('retrying_saved_verification');continue
  if response.get('ok')is True and isinstance(response.get('result'),dict)and response['result'].get('status')=='retry_scoring':
   if not can_retry_scoring():return result,pauses,paused_seconds
   progress('retrying_fresh_scoring');checkpoint();sleep(1);continue
  if response.get('ok')is not False or response.get('error')!='Paused':return result,pauses,paused_seconds
  pauses+=1;begin=clock();progress('waiting_for_controller')
  while True:
   checkpoint()
   if idle():break
   # Prompt cancellation/lease-loss checks without flooding the controller.
   for _ in range(5):checkpoint();sleep(1)
  checkpoint();paused_seconds+=clock()-begin;progress('retrying_saved_packet')

def handoff_remaining(value,now):
 """Advisory bounded handoff; malformed/stale/clock-shifted data cannot block."""
 try:remaining=float(value['until_utc'])-now
 except (KeyError,ValueError,TypeError):return 0.
 return remaining if 0<remaining<=3 else 0.
