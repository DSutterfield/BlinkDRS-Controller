set -eu
sudo -n systemd-run --quiet --collect --unit=blink-dell-thread-recognition-20261214 --uid=dan -p CPUQuota=100% -p MemoryMax=1024M -p MemorySwapMax=0 -p TimeoutStopSec=5 -p Nice=19 -p IOWeight=1 -p RuntimeMaxSec=3600 /home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B /home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214/qualify.py
