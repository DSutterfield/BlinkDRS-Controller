from pathlib import Path
import sys,json
P=Path(__file__).resolve().parent;H=Path('C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper');c=json.loads((H/'config.json').read_text());sys.path[:0]=[str(P/'stage/helper/source'),*c['libraries']]
from ort_proposals import verify_vendor
verify_vendor(H/'versions/1.0.0/vendor');print('Installed CPU runtime fingerprints verified; no dependency replacement')
