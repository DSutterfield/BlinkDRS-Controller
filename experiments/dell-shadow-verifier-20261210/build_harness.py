from pathlib import Path
import shutil,ast
P=Path(__file__).resolve().parent;T=P.parent/'dell-private-verifier-20261210'
s=(T/'comparison_case.py').read_text().replace('Private exact-output comparison1.0.0','Broader shadow replay comparison1.1.0')
s=s.replace("mode=sys.argv[1];sys.path[:0]", "mode=sys.argv[1];assert mode=='baseline';sys.path[:0]")
s=s.replace("out['recovered_sha256']=sha(canonical(encode_rows(recovered,True)));", "(run/'recovered-values.json').write_bytes(canonical(encode_rows(recovered,True)));out['recovered_sha256']=sha(canonical(encode_rows(recovered,True)));")
needle="out['prepared_count']=len(prepared)"
assert s.count(needle)==1
s=s.replace(needle,needle+";(run/'prepared-values.json').write_bytes(canonical([dict(item=encode_rows([item],True)[0],identity_id=iid,similarity=similarity,ranks=ranks,cat_review=item.get('_cat_review'),dog_review=item.get('_dog_review'))for item,iid,similarity,ranks in prepared]))")
s=s.replace("    return sha(canonical(result))", "    (run/'publication-values.json').write_bytes(canonical(result))\n    return sha(canonical(result))")
needle="try:\n m=json.loads((C/'manifest.json').read_text())"
assert s.count(needle)==1
s=s.replace(needle,"native_connect=sqlite3.connect\ndef private_connect(*args,**kwargs):\n assert 'blink_catalog.db'not in str(args[0]),'Live catalog cannot be a shadow target'\n return native_connect(*args,**kwargs)\nsqlite3.connect=private_connect\n"+needle)
ast.parse(s);(P/'comparison_case.py').write_text(s)
shutil.copyfile(T/'private_job.py',P/'private_job.py');shutil.copyfile(T/'route-flags.json',P/'route-flags.json')
print('Built private baseline-only native replay harness with full semantic comparison outputs')
