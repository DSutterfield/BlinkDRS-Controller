from pathlib import Path
import difflib,hashlib,json,ast
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');D=P/'candidate';D.mkdir(exist_ok=True)
def endings(data,old):
 a=old.replace(b'\r\n',b'\n').split(b'\n');b=data.replace(b'\r\n',b'\n').split(b'\n');ends=[b'\r\n'if l.endswith(b'\r')else b'\n'for l in old.split(b'\n')[:-1]];out=[b'\r\n'if old.count(b'\r\n')>old.count(b'\n')/2 else b'\n']*(len(b)-1)
 for i,j,n in difflib.SequenceMatcher(a=a,b=b,autojunk=False).get_matching_blocks():
  for k in range(n):
   if i+k<len(ends)and j+k<len(out):out[j+k]=ends[i+k]
 return b''.join(l+out[i]for i,l in enumerate(b[:-1]))+b[-1]
for n in('pc_helper_snapshot.py','pc_helper_bridge.py','release_info.py'):
 s=(P/'snapshot_candidate.py').read_text()if n=='pc_helper_snapshot.py'else(R/n).read_text()
 if n=='pc_helper_snapshot.py':s=s.replace('"""Build reference-only SQLite directly; never clone/delete a full catalog."""','"""Reference export 1.2.140, 2026-12-10: copy only exact usable Type inputs."""')
 if n=='pc_helper_bridge.py':
  s=s.replace('1.2.139, 2026-12-09: trusted validation-cache switch','1.2.140, 2026-12-10: trusted bounded reference-copy switch')
  needle="    audit=config.get('validation_cache_audit_directory','') if live else ''"
  assert s.count(needle)==1
  s=s.replace(needle,"    bounded=config.get('bounded_reference_export',False) if live else False\n    if type(bounded)is not bool:raise ValueError('Invalid server bounded reference setting')\n    os.environ['BLINK_BOUNDED_TYPE_EXPORT']='1'if bounded else'0'\n"+needle)
 if n=='release_info.py':s=s.replace('1.2.139','1.2.140').replace('2026-12-09','2026-12-10')
 ast.parse(s);(D/n).write_bytes(endings(s.encode(),(R/n).read_bytes()))
(P/'candidate-hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in D.glob('*.py')},indent=2))
print('Prepared minimal three-file release; no pixel cache or scoring change')
