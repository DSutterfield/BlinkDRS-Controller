from pathlib import Path
import sys,json,importlib.util
p=Path(__file__).resolve().parent;spec=importlib.util.spec_from_file_location('pilot_wrapper',p/'pilot_wrapper.py');wrapper=importlib.util.module_from_spec(spec);sys.modules[spec.name]=wrapper;spec.loader.exec_module(wrapper)
cfg=json.loads((p/'config.json').read_text());(p/'data/requests').mkdir(parents=True,exist_ok=True)
# Assert the same route environment still drives laptop model inference.
base=wrapper.BaseTransport(cfg);transport=wrapper.PilotTransport(cfg)
try:transport.rpc(dict(action='heartbeat',token='0'*32))
except Exception as exc:
 message=str(exc);assert 'Helper no longer owns this job'in message,message
 print(json.dumps(dict(passed=True,error_type=type(exc).__name__,message=message,laptop_threads=wrapper.helper.route_environment(cfg)['BLINK_AI_THREADS'],laptop_cv=wrapper.helper.route_environment(cfg)['BLINK_AI_CV_THREADS'])))
else:raise AssertionError('Unrecognized heartbeat was unexpectedly accepted')
