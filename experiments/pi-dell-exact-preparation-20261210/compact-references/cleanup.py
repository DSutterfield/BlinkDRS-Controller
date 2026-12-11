from pathlib import Path
M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');OWN='Pi compact reference preparation20261210\n'
if M.exists()and M.read_text()==OWN:M.unlink()
