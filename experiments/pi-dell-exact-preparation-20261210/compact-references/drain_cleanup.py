from pathlib import Path
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused')
if not(P/'deploy-in-progress').exists()and M.exists()and M.read_text()=='BlinkDRS compact reference rollout20261210\n':M.unlink()
