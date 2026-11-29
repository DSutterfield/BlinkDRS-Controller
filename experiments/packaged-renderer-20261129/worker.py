from pathlib import Path
import sys,json
P=Path(__file__).resolve().parent;role,num=sys.argv[1:];c=P/f'{role}-{num}-config.json';cfg=json.loads(c.read_text());sys.path[:0]=cfg['libraries'];from pc_helper_background import slot
slot(str(c),int(num))
