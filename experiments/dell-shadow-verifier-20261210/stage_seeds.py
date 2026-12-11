from pathlib import Path
import json,zipfile,subprocess
P=Path(__file__).resolve().parent;rows={r['catalog_id']:r for r in json.loads((P/'available-private.json').read_text())};primary=[43060,43084,43087,43093,43097,43104,43101,43094,43102,43106,43109,43111];extras=[43091,43095,43096,43099,43100,43103,43105,43107,43108,43110,43112,43074,43045,43036,43025,43021,42978,42930]
ids=[cid for cid in primary+extras if cid in rows];(P/'seed-selection.json').write_text(json.dumps(dict(primary=primary,candidates=[rows[i]for i in ids]),indent=2))
with zipfile.ZipFile(P/'seeds-private.zip','w',zipfile.ZIP_DEFLATED)as z:
 z.write(P/'seed-selection.json','selection.json')
 for cid in ids:
  root=Path(rows[cid]['path'])
  for n in('manifest.json','pending-result.json','receipt.json'):z.write(root/n,str(cid)+'/'+n)
print('Selected12primary clips across five cameras, plus safe replacement candidates; staging only private copies')
subprocess.run(['dotnet','C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll','upload',str(P/'seeds-private.zip'),'/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210/seeds-private.zip'],check=True)
