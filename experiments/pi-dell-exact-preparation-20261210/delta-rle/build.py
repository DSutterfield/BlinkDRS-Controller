from pathlib import Path
import shutil,ast
P=Path(__file__).resolve().parent;Q=P.parent/'pi-exact-preparation-20261210'
shutil.copytree(Q/'candidate',P/'candidate',dirs_exist_ok=True)
for n in('comparison_case.py','route-flags.json','run_tests.py','test_exact_preparation.py','test_reference_freshness.py','existing_cache_tests.py','pi-source-hashes.json'):shutil.copyfile(Q/n,P/n)
f=P/'candidate/portable_video.py';s=f.read_text().replace("self.encoding not in('raw','zlib1')","self.encoding not in('raw','zlib1','delta-rle')").replace("if self.encoding=='zlib1':","if self.encoding in('zlib1','delta-rle'):")
old="started=time.monotonic();encoded=zlib.compress(data,1);self.stats['compression_seconds']+=time.monotonic()-started"
new="""started=time.monotonic()
                if self.encoding=='delta-rle':
                    import numpy as np
                    planes=np.empty((3,reader.height,reader.width),dtype=np.uint8);planes[0]=image[:,:,0]
                    np.subtract(image[:,:,1],image[:,:,0],out=planes[1]);np.subtract(image[:,:,2],image[:,:,1],out=planes[2])
                    compressor=zlib.compressobj(1,zlib.DEFLATED,15,8,zlib.Z_RLE);encoded=compressor.compress(planes)+compressor.flush()
                else:encoded=zlib.compress(data,1)
                self.stats['compression_seconds']+=time.monotonic()-started"""
assert s.count(old)==1;s=s.replace(old,new)
old="value=pixels;self.stats['decompressed_hits']+=1;self.stats['decompression_seconds']+=time.monotonic()-started"
new="""if self.encoding=='delta-rle':
                        planes=np.frombuffer(pixels,dtype=np.uint8).reshape(3,reader.height,reader.width);image=np.empty((reader.height,reader.width,3),dtype=np.uint8)
                        image[:,:,0]=planes[0];np.add(planes[0],planes[1],out=image[:,:,1]);np.add(image[:,:,1],planes[2],out=image[:,:,2]);value=image.tobytes(order='C')
                    else:value=pixels
                    self.stats['decompressed_hits']+=1;self.stats['decompression_seconds']+=time.monotonic()-started"""
assert s.count(old)==1;s=s.replace(old,new);f.write_text(s)
f=P/'comparison_case.py';s=f.read_text().replace("'zlib1'if mode=='candidate'","'delta-rle'if mode=='candidate'")
needle="out['recovered_count']=len(recovered);out['prepared_count']=len(prepared)"
assert needle in s;s=s.replace(needle,needle+"\n  (run/'prepared-values.json').write_text(json.dumps([dict(key=item['key'],subject_type=item['subject_type'],identity_id=iid,similarity=similarity,ranks=ranks,cat_review=item.get('_cat_review'),dog_review=item.get('_dog_review'))for item,iid,similarity,ranks in prepared],indent=2))")
f.write_text(s)
f=P/'comparison_case.py';s=f.read_text().replace("([str(P/'candidate')]if mode!='baseline'else[])","([str(P/'frame_only')]if mode=='frame-only'else [str(P/'candidate')]if mode!='baseline'else[])").replace("'delta-rle'if mode=='candidate'","'delta-rle'if mode in('candidate','frame-only')")
f.write_text(s);(P/'frame_only').mkdir(exist_ok=True);shutil.copyfile(P/'candidate/portable_video.py',P/'frame_only/portable_video.py')
f=P/'run_tests.py';s=f.read_text().replace("('new_exact',P/'test_exact_preparation.py')","('new_exact',P/'test_exact_preparation.py'),('delta_exact',P/'test_exact_delta.py'),('fresh_refs',P/'test_reference_freshness.py')");f.write_text(s)
for f in P.rglob('*.py'):ast.parse(f.read_text())
print('Built isolated exact uint8 channel-delta/RLE candidate; no production changes')
