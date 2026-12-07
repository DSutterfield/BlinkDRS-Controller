"""Opt-in CPU execution of the same pinned FP32 proposal graph.

All preprocessing, output validation, NMS, thresholds and motion-zone checks
remain in CatProposalDetector. The runtime is an isolated, pinned dependency.
"""
from pathlib import Path
import hashlib,json,sys,os

MANIFEST_SHA256='bc7667ac141b8e347aef8b678cd83a48aeb4d9db06ceba7c43d65cec6d9991be'

def verify_vendor(folder):
    folder=Path(folder).resolve();raw=(folder/'blink-runtime-manifest.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=MANIFEST_SHA256:raise ValueError('Proposal runtime manifest fingerprint mismatch')
    info=json.loads(raw)
    if info.get('version')!='1.23.2' or not isinstance(info.get('files'),dict):raise ValueError('Unsupported proposal runtime')
    for name,digest in info['files'].items():
        target=(folder/name).resolve()
        if not target.is_relative_to(folder) or not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest()!=digest:
            raise ValueError('Proposal runtime file fingerprint mismatch: '+name)
    actual={str(f.relative_to(folder)).replace('\\','/') for f in folder.rglob('*')
            if f.is_file() and '__pycache__' not in f.parts and f.suffix!='.pyc' and f.name!='blink-runtime-manifest.json'}
    if actual!=set(info['files']):raise ValueError('Unexpected proposal runtime files')
    return folder

class CpuNet:
    def __init__(self,path,threads):
        if os.name!='nt' or threads not in (1,2,3):raise ValueError('Unsupported CPU proposal runtime platform/budget')
        folder=verify_vendor(Path(__file__).resolve().parent.parent/'vendor')
        if str(folder)not in sys.path:sys.path.insert(0,str(folder))
        import onnxruntime as ort
        if ort.__version__!='1.23.2' or not Path(ort.__file__).resolve().is_relative_to(folder):raise ValueError('Proposal runtime import mismatch')
        ort.disable_telemetry_events()
        options=ort.SessionOptions();options.intra_op_num_threads=threads;options.inter_op_num_threads=1
        options.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
        options.add_session_config_entry('session.intra_op.allow_spinning','0')
        self.session=ort.InferenceSession(str(path),sess_options=options,providers=['CPUExecutionProvider'])
        if self.session.get_providers()!=['CPUExecutionProvider']:raise ValueError('Unexpected proposal execution provider')
        inputs=self.session.get_inputs()
        if len(inputs)!=1 or inputs[0].shape!=[1,3,640,640] or inputs[0].type!='tensor(float)':raise ValueError('Unexpected proposal graph input')
        self.input_name=inputs[0].name;self.value=None
    def setInput(self,value):
        self.value=value
    def forward(self):
        if self.value is None:raise ValueError('Missing proposal tensor')
        value=self.value;self.value=None
        return self.session.run(None,{self.input_name:value})[0]
