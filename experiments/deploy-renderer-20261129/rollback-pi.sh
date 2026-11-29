set -eu
python3 -B - <<'PY'
exec(open('/home/dan/BlinkDRS-offline/deploy-renderer-20261129/deploy-common.py').read())
assert idle(),'Wait for Live View/manual recording before rollback'
assert(H/'claims-paused').exists()
with closing(sqlite3.connect(D.as_uri()+'?mode=ro',uri=True))as c:assert not c.execute("SELECT 1 FROM pc_helper_leases WHERE status='leased'").fetchone(),'Drain or return PC jobs before rollback'
old=json.loads((B/'files.json').read_text())
for n,h in old.items():assert h and sha(B/'source'/n)==h,n
for u in('blink-pi-standby.service','blink-identity.service','blink-dvr.service'):system('stop',u)
before=protected()
for n in old:replace(B/'source'/n,R/n)
replace(B/'helper-config.json',H/'config.json');(H/'config.json').chmod(0o600)
replace(B/'standby-policy.json',R/'.pi-standby-policy.json');(R/'.pi-standby-policy.json').chmod(0o600)
for u in('blink-dvr.service','blink-identity.service','blink-pi-standby.service'):
 f=Path('/etc/systemd/system')/(u+'.d')/('z'*40+'-c128-20261129.conf');subprocess.run(['sudo','-n','rm','-f','--',str(f)],check=True)
assert protected()==before
system('daemon-reload');system('start','blink-dvr.service');system('start','blink-identity.service')
print('Previous Pi source/config restored; catalog and later human reviews preserved. Keep claims paused until Windows H52 is restored and ready.')
PY
