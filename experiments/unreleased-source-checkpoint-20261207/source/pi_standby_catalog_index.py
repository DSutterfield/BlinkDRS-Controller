"""Pi standby catalog migration 1.0.0, 2026-12-01: fast offline-PC lookup.

Run once for each standby production catalog, with helper claims paused and
existing leases drained. This adds only an index; it changes no catalog rows.
"""
import argparse,sqlite3,time
from contextlib import closing
VERSION='1.0.0'
UPDATED='2026-12-01'
INDEX='pc_helper_acceptance'
COLUMNS=['status','accepted_at','owner']
def ensure_index(db,timeout=180,stop=lambda:False):
    deadline=time.monotonic()+timeout
    with closing(sqlite3.connect(db,timeout=3))as c:
        c.set_progress_handler(lambda:int(time.monotonic()>deadline or stop()),10000)
        c.execute('CREATE INDEX IF NOT EXISTS pc_helper_acceptance ON pc_helper_leases(status,accepted_at,owner)')
        c.commit()
        columns=[r[2]for r in c.execute('PRAGMA index_info(pc_helper_acceptance)')]
        entry=c.execute("SELECT tbl_name FROM sqlite_master WHERE type='index'AND name=?",(INDEX,)).fetchone()
        if entry!=('pc_helper_leases',)or columns!=COLUMNS:
            raise ValueError('Existing acceptance index has an unexpected definition')
        return columns
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',required=True)
    print(ensure_index(p.parse_args().db))
