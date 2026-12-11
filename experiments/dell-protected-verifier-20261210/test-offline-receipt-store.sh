set -eu
sudo -n unshare --mount --propagation private python3 - <<'PY'
import os,subprocess,sys,json,pwd
root='/var/lib/blinkdrs-verifier';subprocess.run(['umount',root+'/results'],check=True)
role=pwd.getpwnam('blink-verifier');os.setgroups([]);os.setgid(role.pw_gid);os.setuid(role.pw_uid)
sys.path.insert(0,'/opt/blinkdrs-verifier-v1');from verifier_gateway import Gateway
from verifier_wire import Rejected
assert not os.path.ismount(root+'/results')and not os.access(root+'/results',os.W_OK)
try:Gateway(root,'dell-verifier-v1').dispatch(dict(op='health',seq=1))
except Rejected:pass
else:raise AssertionError('Offline results store was accepted')
print(json.dumps(dict(passed=True,missing_archive_results_refused=True,system_card_fallback_not_writable=True,isolated_mount_namespace=True,host_mount_unchanged=True)))
PY
python3 - <<'PY'
import os,json
assert os.path.ismount('/var/lib/blinkdrs-verifier/results')and os.path.ismount('/var/lib/blinkdrs-verifier/inputs/blobs')
print(json.dumps(dict(host_archive_mounts_active=True)))
PY
