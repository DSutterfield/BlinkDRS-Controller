from pathlib import Path
M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused')
if M.exists()and M.read_text()=='Pi broader shadow reference20261210\n':M.unlink()
