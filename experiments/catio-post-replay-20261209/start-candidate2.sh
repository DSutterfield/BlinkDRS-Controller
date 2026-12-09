set -eu
python3 - <<'PY'
from pathlib import Path
import json,hashlib
p=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');(p/'candidate-hashes.json').write_text(json.dumps({f.name:hashlib.sha256(f.read_bytes()).hexdigest()for f in(p/'candidate').glob('*.py')},indent=2))
PY
sudo -n systemd-run --quiet --wait --pipe --unit=blink-catio-final-focused-tests-20261209 --uid=dan -p CPUQuota=100% -p MemoryMax=1536M -p MemorySwapMax=0 -p Nice=19 -p RuntimeMaxSec=3min /home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B -c "import sys,os,unittest;sys.path[:0]=['/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209/candidate','/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209/tests','/home/dan/BlinkDRS-Controller'];os.environ.update(BLINK_PREPARED_IDENTITY_SCORING='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1');r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromNames(['test_prepared_identity_scoring','test_pc_helper_scoring_fences','test_working_identity']));sys.exit(0 if r.wasSuccessful() else 1)"
sudo -n systemd-run --quiet --unit=blink-catio-candidate2-20261209 --uid=dan -p CPUQuota=100% -p MemoryMax=1536M -p MemorySwapMax=0 -p Nice=19 -p IOWeight=1 -p RuntimeMaxSec=15min /usr/bin/env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 /home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B /home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209/case-candidate.py candidate2
sudo -n systemd-run --quiet --unit=blink-catio-candidate2-observer-20261209 --uid=dan -p CPUQuota=50% -p MemoryMax=128M -p MemorySwapMax=0 -p Nice=19 -p RuntimeMaxSec=17min /usr/bin/python3 -B /home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209/observer.py candidate2
