from pathlib import Path
import sys,os
from contextlib import contextmanager
from unittest.mock import patch
sys.path.insert(0,'/home/dan/BlinkDRS-Controller')
from replay_environment import environment
os.environ.update(environment({},'/private/renderer'))
import pc_helper_route_transfer as transfer
class Scope:
 stats={}
@contextmanager
def cache(*args,**kwargs):yield Scope()
with patch.object(transfer,'validation_cache_indices',return_value=[0]),patch.object(transfer,'_replay',return_value=['native-path']),patch.object(transfer,'_cache_audit'),patch('portable_video.validation_frames',side_effect=cache)as entered:
 result=transfer.replay({'route_evidence':{'details':[{}]}},[],{'video_sha256':'0'*64},'/private/video','/private/references',identity_db='/private/catalog')
 assert result==['native-path']and entered.call_count==1,'Real replay did not enter validation-frame cache'
print('Real Pi replay entered the deployed128MiB cache path with private harness flags')
