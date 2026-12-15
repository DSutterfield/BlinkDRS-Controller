set -eu
sudo -n systemctl stop blink-dell-thread-snapshot-20261214.service || true
sudo -n systemd-run --quiet --collect --unit=blink-dell-thread-snapshot-20261214 --uid=dan -p CPUQuota=100% -p MemoryMax=3G -p MemorySwapMax=0 -p TimeoutStopSec=5 -p Nice=19 -p IOWeight=1 -p RuntimeMaxSec=600 /usr/bin/python3 -B /home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214/finish_snapshot.py
