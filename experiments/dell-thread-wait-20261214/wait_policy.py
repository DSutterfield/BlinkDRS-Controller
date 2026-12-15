"""Private process-local idle-thread policy experiment1.0.0."""
import os,ctypes
def configure(mode):
 if mode not in('baseline-before','candidate','baseline-after'):raise ValueError('Unknown private wait-policy arm')
 if mode=='candidate':os.environ.update(OMP_WAIT_POLICY='PASSIVE',KMP_BLOCKTIME='0')
def state(runtime):
 library=ctypes.CDLL(str(runtime/'lib/torch/lib/libiomp5md.dll'));library.kmp_get_blocktime.argtypes=[];library.kmp_get_blocktime.restype=ctypes.c_int
 return dict(blocktime_ms=library.kmp_get_blocktime(),wait_policy=os.environ.get('OMP_WAIT_POLICY'),blocktime_environment=os.environ.get('KMP_BLOCKTIME'))
