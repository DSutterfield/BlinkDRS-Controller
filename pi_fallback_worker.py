"""Pi standby helper 1.0.2 (2026-12-02); bounded route frames and post-inference model release."""
import argparse
from contextlib import closing
import gc
import hashlib
import json
import logging
import os
import re
from pathlib import Path
import shutil
import signal
import sqlite3
import time

VERSION = '1.0.2'
UPDATED = '2026-12-02'
OWNER = 'PI-fallback-slot-1'
GRACE = 180

def cleanup_route_spool(root):
    """After taking the exclusive worker lock, reclaim only our orphaned frames."""
    root = Path(root)
    if root.is_symlink():raise ValueError('Frame spool root must not be a symlink')
    root.mkdir(parents=True,exist_ok=True)
    for folder in root.iterdir():
        if folder.is_symlink() or not folder.is_dir() or not re.fullmatch(r'blink-route-frames-[a-z0-9_]{8}',folder.name):continue
        if folder.resolve().parent != root.resolve():continue
        children=list(folder.iterdir())
        if any(f.is_symlink() or not f.is_file() or not re.fullmatch(r'(0|[1-9][0-9]{0,3})\.(gray|partial)',f.name) or int(f.name.split('.')[0])>=5400 for f in children):continue
        for file in children:file.unlink()
        folder.rmdir()

def connection(db):
    c = sqlite3.connect(Path(db).resolve().as_uri() + '?mode=ro', uri=True, timeout=3)
    c.row_factory = sqlite3.Row
    return c

def pc_present(conn, now):
    return conn.execute('''SELECT 1 FROM pc_helper_leases WHERE owner<>?
        AND ((status='leased' AND expires>?) OR (status='accepted' AND accepted_at>?))
        LIMIT 1''', (OWNER, now, now-GRACE)).fetchone() is not None

def eligible(db, now=None):
    """Fail closed on uncertainty; wait for PC leases and a queue-age grace."""
    now = time.time() if now is None else now
    with closing(connection(db)) as c:
        c.execute('BEGIN')
        if pc_present(c, now):
            return False
        return c.execute('''SELECT 1 FROM identity_analysis_jobs j JOIN clips c
            ON c.id=j.catalog_id WHERE c.local_present=1
            AND julianday(j.updated_at)<=julianday(?,'unixepoch')
            AND (j.state='queued' OR (j.state='running' AND EXISTS
              (SELECT 1 FROM pc_helper_leases h WHERE h.catalog_id=j.catalog_id
               AND h.status='leased' AND h.owner<>? AND h.expires<=?))) LIMIT 1''',
            (now-GRACE, OWNER, now)).fetchone() is not None

def return_to_pc(db, token, now=None):
    """Fence unfinished Pi evidence and requeue atomically, without retry debt."""
    now = time.time() if now is None else now
    # Most checkpoints have no returning PC. Avoid taking SQLite's writer
    # lock in that case, then recheck everything under the lock if needed.
    with closing(connection(db)) as reader:
        row = reader.execute("SELECT catalog_id,status,owner FROM pc_helper_leases WHERE token=?", (token,)).fetchone()
        if row is None or row[2] != OWNER:
            raise ValueError('Fallback does not own this attempt')
        if row[1] != 'leased' or not pc_present(reader, now):
            return False
    with closing(sqlite3.connect(db, timeout=30)) as c, c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute("SELECT catalog_id,status,owner FROM pc_helper_leases WHERE token=?", (token,)).fetchone()
        if row is None or row[2] != OWNER:
            raise ValueError('Fallback does not own this attempt')
        if row[1] != 'leased' or not pc_present(c, now):
            return False
        c.execute("UPDATE pc_helper_leases SET status='retired' WHERE token=? AND status='leased'", (token,))
        c.execute("""UPDATE identity_analysis_jobs SET state='queued',
            message='Pi standby yielded unfinished work to returning PC helpers',
            updated_at=CURRENT_TIMESTAMP WHERE catalog_id=? AND state='running'""", (row[0],))
        return True

def digest(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1024*1024), b''):
            h.update(b)
    return h.hexdigest()

def verify(source, cfg, expected):
    assert digest(__file__) == expected, 'Fallback source fingerprint mismatch'
    assert cfg['enabled'] and cfg['production'] and cfg['max_slots'] == 3
    assert cfg['motion_presence_discovery'] is False
    for name, h in cfg['source_sha256'].items():
        assert Path(name).name == name and digest(source/name) == h, name
    for name, h in cfg['asset_sha256'].items():
        asset = (Path(cfg['models'])/name).resolve()
        assert asset.is_relative_to(Path(cfg['models']).resolve()) and digest(asset) == h, name
    assert digest(cfg['source_ffmpeg']) == cfg['renderer_sha256']
    for name, h in cfg['route_asset_sha256'].items():
        assert Path(name).name == name and digest(source/'ai-models'/name) == h, name

def reclaim_unused_memory():
    """Collect unreachable objects and return unused allocator pages only."""
    gc.collect()
    try:
        import ctypes
        trim = ctypes.CDLL(None).malloc_trim
        trim.argtypes = [ctypes.c_size_t]
        trim.restype = ctypes.c_int
        trim(0)
    except (AttributeError, OSError):
        pass


def release_inference_state(models):
    """Inference has returned immutable packet bytes; validation uses no models.

    run_one still holds its models argument during commit. Clear that object's
    state too, including detector cycles and feature caches, before freeing
    allocator pages. No models or evidence are released during inference.
    """
    models.__dict__.clear()
    reclaim_unused_memory()

class LocalTransport:
    def __init__(self, root, cfg, before_commit=None):
        self.root, self.cfg, self.token = Path(root), cfg, None
        self.before_commit = before_commit
    def rpc(self, request):
        from pc_helper_bridge import dispatch
        action = request['action']
        if action == 'claim' and not eligible(self.cfg['db']):
            return None
        if action in ('heartbeat', 'commit') and self.token and return_to_pc(self.cfg['db'], self.token):
            raise RuntimeError('Pi standby yielded to PC')
        if action == 'commit' and self.before_commit is not None:
            callback, self.before_commit = self.before_commit, None
            callback()
        result = dispatch(self.root, request)
        if action == 'claim' and result:
            self.token = result['token']
            if return_to_pc(self.cfg['db'], self.token):
                return None
        return result
    def download(self, relative, target):
        from pc_helper_queue import path_in
        shutil.copyfile(path_in(self.root, relative), target)
    def upload(self, source, relative):
        from pc_helper_queue import path_in
        target = path_in(self.root, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        stage = target.with_suffix('.pi-copy.partial')
        shutil.copyfile(source, stage)
        os.replace(stage, target)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--self-sha', required=True)
    parser.add_argument('--policy', type=Path, required=True)
    parser.add_argument('--policy-sha', required=True)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    import sys
    sys.path.insert(0, str(args.source))
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    root = args.root.resolve(); workspace = root/'pi-fallback';workspace.mkdir(exist_ok=True)
    import fcntl
    lock = (workspace/'worker.lock').open('a+b');fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    stopping = False
    def stop(*unused):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGTERM, stop);signal.signal(signal.SIGINT, stop)
    def load_cfg():
        assert digest(args.policy) == args.policy_sha, 'Fallback policy fingerprint mismatch'
        base = json.loads((root/'config.json').read_text())
        policy = json.loads(args.policy.read_text())
        assert base['source_sha256'] == policy['source_sha256'], 'Paired source release changed; update fallback policy'
        for k,v in policy.items():
            if k not in ('enabled','production','db','archive','controller_url','max_slots'):
                base[k] = v
        return base
    cfg = load_cfg()
    verify(args.source, cfg, args.self_sha)
    from pc_helper_background import route_environment, review_pilot_environment, cleanup_completed
    os.environ.update(route_environment(cfg));os.environ.update(review_pilot_environment(cfg))
    os.environ.update(BLINK_AI_THREADS='1', BLINK_AI_CV_THREADS='1', BLINK_PROPOSAL_THREADS='1',
        OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
        BLINK_SOURCE_FFMPEG=cfg['source_ffmpeg'], BLINK_POSSIBLE_ID_ZOOM='0', BLINK_SHADOW_ADJUSTMENT='0',
        BLINK_MOTION_PRESENCE_DISCOVERY='0')
    if args.once:
        spool=Path(cfg['archive'])/'.pi-route-frame-spool'
        cleanup_route_spool(spool)
        os.environ.update(BLINK_ROUTE_FRAME_CACHE_MB='64', BLINK_ROUTE_FRAME_SPOOL_DIR=str(spool))
    models = None
    def status(state, **fields):
        p = workspace/'status.json';t = p.with_suffix('.partial')
        t.write_text(json.dumps(dict(version=VERSION,date_updated=UPDATED,state=state,updated_at=time.time(),**fields)))
        os.replace(t,p)
    logging.info('Pi standby %s: one slot, %ss grace, source checks enabled', VERSION, GRACE)
    try:
        while not stopping:
            try:
                cfg = load_cfg()
                if not cfg.get('enabled') or (root/'claims-paused').exists() or not eligible(cfg['db']):
                    status('standby');models = None;gc.collect()
                    if args.once:break
                    time.sleep(10);continue
                verify(args.source, cfg, args.self_sha)
                if models is None:
                    status('loading')
                    from identity_models import LocalModels
                    from cat_proposals import CatProposalDetector, MODEL_FILE
                    models = LocalModels(cfg['models'])
                    models.cat_proposal_detector = CatProposalDetector(models.cv2,args.source/'ai-models'/MODEL_FILE)
                from pc_helper_client import run_one
                from identity_worker import wait_for_controller
                def before_commit():
                    nonlocal models
                    release_inference_state(models)
                    models = None
                # The supervisor launches one clip per process. Persistent
                # manual mode retains its model-reuse/thread-init lifecycle.
                transport = LocalTransport(root,cfg,before_commit=before_commit if args.once else None);last_check = 0.0
                def checkpoint():
                    nonlocal last_check
                    if stopping:return True
                    if time.monotonic()-last_check < 5:return False
                    last_check = time.monotonic()
                    if transport.token and return_to_pc(cfg['db'],transport.token):return True
                    wait_for_controller(True,cfg.get('controller_url','http://127.0.0.1:8000'))
                    return stopping
                status('analyzing')
                result = run_one(transport,models,workspace,cfg['contract'],OWNER,stop_check=checkpoint)
                if result:
                    safe = {k:v for k,v in result.items()if k!='token'}
                    (workspace/'last-result.json').write_text(json.dumps(safe));logging.info('Accepted standby clip %s',result['catalog_id'])
                cleanup_completed(workspace)
                if args.once:break
            except Exception:
                logging.exception('Pi standby deferred; PC slots unchanged')
                status('deferred')
                if args.once:raise
                time.sleep(15)
    finally:
        status('stopped')

if __name__ == '__main__':
    main()

