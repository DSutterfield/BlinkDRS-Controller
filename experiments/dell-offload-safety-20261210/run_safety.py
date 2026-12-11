"""Private light qualification runner; synthetic catalogs only, no model load."""
from pathlib import Path
import sys, os, json, time, unittest, threading, hashlib, urllib.request
P = Path(__file__).resolve().parent
R = Path('/home/dan/BlinkDRS-Controller') if os.name != 'nt' else Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller')
sys.path[:0] = [str(P), str(P/'tests'), str(R), str(R/'tests')]
os.environ.update(BLINK_AI_THREADS='1', BLINK_AI_CV_THREADS='1', BLINK_PROPOSAL_THREADS='1', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
started = time.time(); stop = threading.Event(); samples = []

def observe():
    while not stop.is_set():
        sample = dict(utc=time.time(), api={})
        for ep in ('health', 'liveview/status', 'liveview/recording', 'clips?limit=20'):
            t = time.monotonic()
            try:
                with urllib.request.urlopen('http://127.0.0.1:8000/api/v1/'+ep, timeout=2) as f: value = json.load(f)
                sample['api'][ep] = dict(ok=True, seconds=time.monotonic()-t)
            except Exception as e: sample['api'][ep] = dict(ok=False, error=type(e).__name__, seconds=time.monotonic()-t)
        samples.append(sample); stop.wait(1)

thread = threading.Thread(target=observe, daemon=True) if os.name != 'nt' else None
if thread: thread.start()
names = ['test_handoff_boundary', 'test_pc_helper_scoring_fences', 'test_reference_snapshot_guard', 'test_pc_helper_queue', 'test_pc_route_transfer']
try:
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(n) for n in names)
    with (P/'test-console.txt').open('w') as f: result = unittest.TextTestRunner(stream=f, verbosity=2).run(suite)
finally:
    stop.set()
    if thread: thread.join(10)
out = dict(passed=result.wasSuccessful(), tests=result.testsRun, failures=len(result.failures), errors=len(result.errors), started_utc=started, finished_utc=time.time(), synthetic_catalogs_only=True, live_writes=False, api_samples=samples)
if os.name != 'nt':
    cg=Path('/sys/fs/cgroup')/(Path('/proc/self/cgroup').read_text().split('0::',1)[1].strip().lstrip('/'))
    out['limits']={n:(cg/n).read_text().strip() for n in ('cpu.max','memory.max','memory.swap.max','memory.peak','memory.events')}
assert all(v['ok'] and v['seconds'] < 1.5 for s in samples for v in s['api'].values()), 'response guard'
(P/'safety-results.json').write_text(json.dumps(out, indent=2)); print(json.dumps({k:v for k,v in out.items() if k!='api_samples'}), flush=True)
sys.exit(0 if out['passed'] else 1)
