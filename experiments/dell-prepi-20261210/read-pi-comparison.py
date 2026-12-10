from pathlib import Path
import zipfile,json,hashlib
P=Path('work/dell-prepi-20261210');z=zipfile.ZipFile(P/'pi-comparison.zip');m=json.loads(z.read('pi-comparison-hashes.json'))
assert len(m)==6
for n,h in m.items():
 assert Path(n).name==n and hashlib.sha256(z.read(n)).hexdigest()==h
 (P/n).write_bytes(z.read(n))
a=json.loads((P/'pi-cache8-paired-result.json').read_text());b=json.loads((P/'pi-cache64-attempt2-result.json').read_text());assert a['passed']and b['passed']and a['recovered_sha256']==b['recovered_sha256'];print(json.dumps(dict(cache8_replay=a['replay_seconds'],cache64_replay=b['replay_seconds'],quality_identical=True,cache64_change_percent=(a['replay_seconds']-b['replay_seconds'])/a['replay_seconds']*100)))