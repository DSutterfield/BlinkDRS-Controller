from pathlib import Path
import json,time
p=Path(__file__).resolve().parent;c=json.loads((p/'control.json').read_text());marker=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused')
while time.time()<c['marker_deadline_utc']:
 if not marker.exists():break
 if marker.read_text()!=c['marker_text']:break
 time.sleep(5)
if marker.exists()and marker.read_text()==c['marker_text']:
 marker.unlink();(p/'pause-expired.json').write_text(json.dumps(dict(utc=time.time(),reason='Thirty-minute drain/setup pause expired; helper settings not changed by Pi guard')))
