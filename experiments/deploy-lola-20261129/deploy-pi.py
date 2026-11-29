exec((__import__('pathlib').Path(__file__).parent/'deploy-common.py').read_text())
import shlex,re
m=json.loads((P/'source-manifest.json').read_text());old=json.loads((B/'files.json').read_text());assert len(m)==170 and all(sha(P/'controller'/n)==h for n,h in m.items());assert json.loads((P/'evidence/rollback-verified.json').read_text())['passed'];assert(H/'claims-paused').exists()and idle()
with closing(sqlite3.connect(D.as_uri()+'?mode=ro',uri=True))as c:assert not c.execute("SELECT 1 FROM pc_helper_leases WHERE status='leased'").fetchone()
cfg=json.loads((H/'config.json').read_text());assert cfg['version']=='1.0.56'and cfg['max_slots']==3
for n,h in old.items():assert(sha(R/n)if(R/n).exists()else None)==h,n
policy=json.loads((B/'standby-policy.json').read_text());newpolicy=dict(policy,version='1.0.57',date_updated='2026-11-29',source_sha256=m,contract='animal-route-replay-v5',cat_presence_paths=True,motion_presence_discovery=False,route_oriented_locations=True)
(P/'standby-policy-new.json').write_text(json.dumps(newpolicy,indent=2));newcfg=dict(cfg,enabled=False,version='1.0.57',date_updated='2026-11-29',source_sha256=m,contract='animal-route-replay-v5',cat_presence_paths=True,motion_presence_discovery=False,route_oriented_locations=True)
(P/'helper-config-new.json').write_text(json.dumps(newcfg,indent=2))
units=('blink-dvr.service','blink-identity.service');dropname='z'*40+'-c129-20261129.conf';drops={u:Path('/etc/systemd/system')/(u+'.d')/dropname for u in units+('blink-pi-standby.service',)};assert all(not f.exists()for f in drops.values())
for unit in drops:
 prior=subprocess.check_output(['systemctl','show',unit,'-p','DropInPaths','--value'],text=True).split();assert all(dropname>Path(n).name for n in prior),'Release override must sort after existing drop-ins'
commands=re.findall(r'^ExecStart=(.+)$',(B/'standby-unit.txt').read_text(),re.M);args=shlex.split(commands[-1]);i=args.index('--policy-sha');assert re.fullmatch('[a-f0-9]{64}',args[i+1]);args[i+1]=sha(P/'standby-policy-new.json');standby='[Service]\nExecStart=\nExecStart='+shlex.join(args)+'\n'
newenv='[Service]\nEnvironment="BLINK_ROUTE_ORIENTED_LOCATIONS=1"\nEnvironment="BLINK_CAT_PRESENCE_PATHS=1"\nEnvironment="BLINK_POSSIBLE_ID_ZOOM=0"\nEnvironment="BLINK_SHADOW_ADJUSTMENT=0"\nEnvironment="BLINK_MOTION_PRESENCE_DISCOVERY=0"\n'
stopped=[];changed=False
try:
 system('stop',units[1]);stopped.append(units[1]);assert idle();system('stop',units[0]);stopped.append(units[0]);before=protected();(B/'protected-before.json').write_text(json.dumps(before));changed=True
 for n in m:replace(P/'controller'/n,R/n)
 replace(P/'helper-config-new.json',H/'config.json');(H/'config.json').chmod(0o600);replace(P/'standby-policy-new.json',R/'.pi-standby-policy.json');(R/'.pi-standby-policy.json').chmod(0o600)
 for u,f in drops.items():
  src=P/(u+'.conf');src.write_text(standby if u=='blink-pi-standby.service'else newenv);subprocess.run(['sudo','-n','install','-D','-m','644',str(src),str(f)],check=True)
 assert protected()==before,'Human reviews/profile data changed during file cutover';(P/'evidence/protected-cutover.json').write_text(json.dumps(dict(passed=True,values=before)))
 system('daemon-reload');system('start',units[0]);stopped.remove(units[0])
 for _ in range(60):
  try:
   about=get('about')
   if about['version']=='1.2.129'and about['date_updated']=='2026-11-29':break
  except Exception:pass
  time.sleep(1)
 else:raise RuntimeError('New controller did not become healthy')
 assert all(sha(R/n)==h for n,h in m.items());system('start',units[1]);stopped.remove(units[1])
 out=dict(deployed=True,utc=time.time(),about=about,pins=170,protected_unchanged=True,pc_slots=3,claims_paused=True,standby_stopped_until_pc_ready=True,excluded_features_off=True);(P/'evidence/pi-deployed.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
except BaseException:
 if changed:
  for u in reversed(units):
   if u not in stopped:system('stop',u);stopped.append(u)
  for n,h in old.items():
   if h:replace(B/'source'/n,R/n)
   else:(R/n).unlink(missing_ok=True)
  replace(B/'helper-config.json',H/'config.json');replace(B/'standby-policy.json',R/'.pi-standby-policy.json')
  for f in drops.values():subprocess.run(['sudo','-n','rm','-f','--',str(f)],check=True)
  system('daemon-reload')
 for u in units:
  if u in stopped:system('start',u)
 raise
