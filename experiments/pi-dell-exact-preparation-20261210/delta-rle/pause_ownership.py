from pathlib import Path
import subprocess,os
M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');OLD='Pi exact preparation private comparison 20261210\n';OWN='Pi exact fast cache private comparison 20261210\n';OLDUNIT='blink-exact-preparation-20261210.service'
def old_active():return subprocess.check_output(['systemctl','show',OLDUNIT,'-p','ActiveState','--value'],text=True).strip()in('active','activating','deactivating')
def atomic(text):
 tmp=M.with_name('claims-paused.fastcache.partial');tmp.write_text(text);os.chmod(tmp,0o600);os.replace(tmp,M)
def acquire():
 assert not old_active(),'Another private heavy test is still active'
 fd=os.open(M,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w')as f:f.write(OWN)
 return 'acquired_for_fresh_drained_comparison'
def release():
 if M.exists()and M.read_text()==OWN:
  if old_active():atomic(OLD)
  else:M.unlink()
