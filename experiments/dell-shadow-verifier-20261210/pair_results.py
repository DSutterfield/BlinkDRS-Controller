from pathlib import Path
import json
from shadow_comparison import differences
def compare_pair(left,right,cid):
 left=Path(left);right=Path(right);read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'));a=read(left/'result.json');b=read(right/'result.json');assert a['passed']and b['passed']and a['publication_context_sha256']==b['publication_context_sha256']
 names=['recovered','prepared'];pending=not(right/'publication-values.json').exists()
 if not pending:names.append('publication')
 comparisons={n:differences(read(left/(n+'-values.json')),read(right/(n+'-values.json')))for n in names}
 return dict(catalog_id=cid,pi_seconds=a['replay_seconds']+a['prepare_seconds'],dell_seconds=b['replay_seconds']+b['prepare_seconds'],source_membership_exact=a['recovered_sha256']==b['recovered_sha256'],prepared_hash_exact=a['prepared_sha256']==b['prepared_sha256'],publication_hash_exact=a['publication_sha256']==b['publication_sha256'],publication_semantics_pending=pending,all_nonfloating_values_and_order_exact=all(v['all_nonfloating_values_and_order_exact']for v in comparisons.values()),maximum_absolute_difference=max(v['maximum_absolute_difference']for v in comparisons.values()),comparisons=comparisons)
