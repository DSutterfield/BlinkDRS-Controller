"""Exact pixels, bounded caches, independent modes and fail-closed disk checks."""
import os,json,tempfile
from pathlib import Path
import numpy as np
from route_frame_store import ExactFrameMap,FrameStores
p=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory()as folder:
 root=Path(folder);expected={}
 bank=ExactFrameMap(2*128*128,root)
 for i in range(100):
  a=((np.arange(128*128,dtype=np.uint32).reshape(128,128)+i*17)%256).astype(np.uint8);expected[i]=a.copy();bank[i]=a;a[:]=0
  assert bank.cache_bytes<=2*128*128
 assert len(bank)==100 and list(bank)==list(range(100))
 for i in reversed(range(100)):
  assert np.array_equal(bank[i],expected[i])and bank[i].dtype==np.uint8
  assert not bank[i].flags.writeable and bank.cache_bytes<=2*128*128
 file=bank.root/'0.gray';bank.cache.clear();bank.cache_bytes=0
 data=bytearray(file.read_bytes());data[7]^=1;file.write_bytes(data)
 try:bank[0]
 except ValueError:pass
 else:raise AssertionError('Corruption not rejected')
 saved=bank.root;bank.close();assert not saved.exists()
 os.environ['BLINK_ROUTE_FRAME_CACHE_MB']='0';os.environ['BLINK_ROUTE_FRAME_SPOOL_DIR']=str(root/'disabled')
 with FrameStores()as stores:assert isinstance(stores.bank(),dict)
 assert not(root/'disabled').exists()
 os.environ['BLINK_ROUTE_FRAME_CACHE_MB']='64';os.environ['BLINK_ROUTE_FRAME_SPOOL_DIR']=str(root/'enabled')
 sentinel=root/'keep';sentinel.write_text('preserved')
 try:
  with FrameStores()as stores:
   a=stores.bank();b=stores.bank();a[0]=expected[0];b[0]=expected[1]
   assert np.array_equal(a[0],expected[0])and np.array_equal(b[0],expected[1])
   raise RuntimeError('Expected cleanup exercise')
 except RuntimeError:pass
 assert not list((root/'enabled').iterdir())and sentinel.read_text()=='preserved'
 os.environ['BLINK_ROUTE_FRAME_CACHE_MB']='broken'
 try:FrameStores()
 except ValueError:pass
 else:raise AssertionError('Invalid cache policy accepted')
out=dict(passed=True,pixels_and_dtype_exact=True,copy_ownership=True,immutable_cache=True,lru_bound_verified=True,corruption_rejected=True,disabled_mode_unchanged=True,independent_banks=True,exception_cleanup=True,unrelated_files_preserved=True)
(p/'frame-store-regression.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
