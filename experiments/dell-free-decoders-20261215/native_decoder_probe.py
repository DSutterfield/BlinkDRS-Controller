"""Native own-child decoder affinity preflight, before any live drain."""
from pathlib import Path
import os,sys,json,subprocess,hashlib
from cpu_pairs import masks,topology,plan,set_self
from decoder_affinity import start

def child(mask,full,renderer=None,video=None):
 set_self(mask);before=masks();outputs=[]
 for target in(mask,full):
  process=start([sys.executable,'-B',str(Path(__file__).resolve()),'--query'],target,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=0x08004000)
  try:out,err=process.communicate(timeout=15)
  except BaseException:process.kill();process.wait();raise
  if process.returncode:raise RuntimeError(err.decode())
  result=json.loads(out);assert result['process_mask']==target
  outputs.append(dict(target=target,reported=result,launch=process._private_affinity))
  if renderer is not None:
   command=[renderer,'-v','error','-nostdin','-cpuflags','0','-threads','1','-flags','+bitexact','-i',video,'-frames:v','1','-vf','scale=iw:ih:flags=accurate_rnd+bitexact','-pix_fmt','bgr24','-f','rawvideo','-']
   decoder=start(command,target,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=0x08004000)
   try:pixels,errors=decoder.communicate(timeout=20)
   except BaseException:decoder.kill();decoder.wait();raise
   if decoder.returncode or not pixels:raise RuntimeError(errors.decode(errors='replace'))
   outputs[-1].update(renderer_launch=decoder._private_affinity,first_frame_bytes=len(pixels),first_frame_sha256=hashlib.sha256(pixels).hexdigest())
 if renderer is not None and len({r['first_frame_sha256']for r in outputs})!=1:raise ValueError('Decoder affinity changed exact rendered pixels')
 if masks()!=before:raise ValueError('Pinned analysis parent changed during decoder launches')
 return dict(worker_mask=mask,worker_mask_unchanged=True,decoders=outputs)

def run(local=False):
 before=masks();info=topology()
 if local:
  values=[c['mask']&-c['mask']for c in info['cores']if c['group']==0 and c['mask']&before['process_mask']];targets=[values[0]|values[1]];layout=None
 else:
  if os.environ.get('COMPUTERNAME','').upper()!='DRS01_SVR':raise ValueError('Native Dell preflight required')
  layout=plan(info);targets=layout['pairs']
 rows=[]
 for mask in targets:
  command=[sys.executable,'-B',str(Path(__file__).resolve()),'--worker',str(mask),str(before['system_mask'])]
  if not local:command.extend([str(Path(os.environ['LOCALAPPDATA'])/'BlinkDRS/DellBenchmark/runtime/ffmpeg/ffmpeg.exe'),str(Path(__file__).resolve().parent/'corpus/44058/video.mp4')])
  result=subprocess.run(command,capture_output=True,text=True,timeout=40,creationflags=0x08004000)
  if result.returncode:raise RuntimeError(result.stderr)
  rows.append(json.loads(result.stdout))
 if not local and len({r['first_frame_sha256']for row in rows for r in row['decoders']})!=1:raise ValueError('Rendered frame changed across physical-core pairs')
 if masks()!=before:raise ValueError('Preflight modified outer process affinity')
 out=dict(passed=True,layout=layout,rows=rows,outer_parent_unchanged=True,created_children_only=True)
 if not local:(Path(__file__).resolve().parent/'decoder-preflight.json').write_text(json.dumps(out,indent=2))
 return out
if __name__=='__main__':
 if sys.argv[1:2]==['--query']:value=masks()
 elif sys.argv[1:2]==['--worker']:value=child(int(sys.argv[2]),int(sys.argv[3]),*(sys.argv[4:6]))
 else:value=run(local=sys.argv[1:]==['--local-selftest'])
 print(json.dumps(value))
