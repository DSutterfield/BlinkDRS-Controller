"""Classify only a proven same-lease, post-acceptance heartbeat race; retain all errors."""
def classify(events,start,end,acceptance_proof):
 errors=[];races=[];unexplained=[]
 for e in events:
  if not(start<=e['utc']<end and(e.get('error')or e.get('server_error'))):continue
  public={k:e.get(k)for k in('utc','started_utc','action','catalog_id','error','server_error')}
  accepted=[v for v in events if e.get('token') and v.get('token')==e['token'] and v.get('action')=='commit' and v.get('server_ok') is True and v.get('server_status')=='accepted' and not v.get('error') and not v.get('server_error') and 0<=e['utc']-v['utc']<=10 and v['started_utc']<e['started_utc']]
  if e.get('action')=='heartbeat' and e.get('server_error')=='Conflict' and not e.get('error') and accepted and acceptance_proof['status']=='accepted' and acceptance_proof['heartbeat_started_utc']==e['started_utc'] and acceptance_proof['heartbeat_returned_utc']==e['utc'] and acceptance_proof['accepted_at']<e['started_utc']:
   public.update(classification='same-lease heartbeat started after database acceptance; commit response overlapped',accepted_commit_returned_utc=max(v['utc']for v in accepted),catalog_id=acceptance_proof['catalog_id'],database_accepted_at=acceptance_proof['accepted_at']);races.append(public)
  else:unexplained.append(public)
  errors.append(public)
 return errors,races,unexplained
