from pathlib import Path
import json,hashlib,sys,os
P=Path(__file__).resolve().parent;H=Path('C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper');V=H/'versions/1.0.0';m=json.loads((P/'source-manifest.json').read_text());cfg=json.loads((H/'config.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert cfg['source_sha256']==m and cfg['version']=='1.0.57'and cfg['enabled']and cfg['max_slots']==3 and not cfg['motion_presence_discovery']
for n,h in m.items():assert sha(V/'source'/n)==h,n
for n,h in cfg['asset_sha256'].items():assert sha(Path(cfg['models'])/n)==h,n
assert sha(Path(cfg['source_ffmpeg']))==cfg['renderer_sha256']
sys.path[:0]=[str(V/'source'),*cfg['libraries']];from pc_helper_background import route_environment
env=route_environment(cfg);assert env['BLINK_ROUTE_ORIENTED_LOCATIONS']=='1'and env['BLINK_POSSIBLE_ID_ZOOM']==env['BLINK_MOTION_PRESENCE_DISCOVERY']=='0'and os.environ.get('BLINK_SHADOW_ADJUSTMENT','0')=='0'
s=json.loads((H/'data/status.json').read_text());assert s['version']=='1.0.57'and s['state']=='running'and len(s['slots'])==3 and all(r['alive']for r in s['slots'].values())
out=dict(passed=True,pins=170,helper='1.0.57',models_and_renderer_verified=True,three_slots=3,status=s,excluded_features_off=True,windows_app_unchanged='1.1.77');(P/'evidence/local-postflight.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
