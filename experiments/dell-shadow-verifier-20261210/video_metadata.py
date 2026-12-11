from pathlib import Path
import sys,json
P=Path('work/dell-shadow-verifier-20261210').resolve();cfg=json.loads(Path('C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper/config.json').read_text(encoding='utf-8-sig'));sys.path[:0]=cfg['libraries'];import cv2;cv2.setNumThreads(1);rows=[]
for r in json.loads((P/'cases.json').read_text()):
 cap=cv2.VideoCapture(str(P/'fixture'/str(r['catalog_id'])/'video.mp4'));fps=cap.get(cv2.CAP_PROP_FPS);count=cap.get(cv2.CAP_PROP_FRAME_COUNT);cap.release();rows.append(dict(catalog_id=r['catalog_id'],fps=fps,frames=count,video_duration_seconds=count/fps,route_duration_seconds=r['duration']))
(P/'video-metadata.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))
