set -eu
test "$(cat /home/dan/.local/share/BlinkDRS/pc-helper/claims-paused)" = "Dell pre-Pi profiling20261210"
sudo -n systemd-run --quiet --unit=blink-prepi-cache64-attempt2-20261210 --uid=dan -p CPUQuota=100% -p MemoryMax=1536M -p MemorySwapMax=0 -p Nice=19 -p IOWeight=1 -p RuntimeMaxSec=12min /usr/bin/env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B /home/dan/BlinkDVR/.deployment-checks/dell-prepi-20261210/pi_replay_check_attempt2.py
sudo -n systemd-run --quiet --unit=blink-prepi-cache64-observer-attempt2-20261210 --uid=dan -p CPUQuota=20% -p MemoryMax=128M -p MemorySwapMax=0 -p Nice=19 -p RuntimeMaxSec=13min /usr/bin/python3 -B /home/dan/BlinkDVR/.deployment-checks/dell-prepi-20261210/pi_observer_attempt2.py replay64-attempt2
