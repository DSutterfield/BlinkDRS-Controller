"""Export the verified Pi runtime from Git without changing a running service.

python tools/export_pinned_runtime.py --revision deployed-pi-1.2.139-20261209 --output <new-folder>
Models, credentials, databases and machine settings are intentionally external.
"""
from pathlib import Path
import argparse,subprocess,json,hashlib,re

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision',default='deployed-pi-1.2.139-20261209')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--manifest',default='deployments/2026-12-09/pi-runtime.json')
    args=parser.parse_args();repo=Path(__file__).resolve().parents[1]
    def git(*values):return subprocess.check_output(['git','-C',str(repo),*values])
    commit=git('rev-parse','--verify',args.revision+'^{commit}').decode().strip()
    if not re.fullmatch('[a-f0-9]{40,64}',commit):raise ValueError('Invalid revision')
    manifest_path=args.manifest.replace(chr(92),'/')
    if manifest_path.startswith('/') or '..' in manifest_path.split('/') or not manifest_path.startswith('deployments/'):
        raise ValueError('Invalid deployment manifest path')
    manifest=json.loads(git('show',commit+':'+manifest_path))
    prefix=manifest.get('source_directory','')
    if prefix not in('','tools/dell-analyzer'):raise ValueError('Invalid runtime source directory')
    files={}
    for name,entry in manifest['files'].items():
        if Path(name).name!=name or name in('.','..'):raise ValueError('Invalid runtime filename')
        data=git('show',commit+':'+(prefix+'/'if prefix else'')+name)
        if hashlib.sha256(data).hexdigest()!=entry['sha256']:
            # Git may normalize line endings. Restore the captured deployment,
            # including mixed endings, before verifying the byte fingerprint.
            normalized=data.replace(b'\r\n',b'\n');mode=entry['line_endings']
            if mode=='crlf':data=normalized.replace(b'\n',b'\r\n')
            elif mode=='lf':data=normalized
            else:
                indices=set(entry['crlf_lines']);lines=normalized.split(b'\n')
                data=b''.join(line+(b'\r\n'if i in indices else b'\n')for i,line in enumerate(lines[:-1]))+lines[-1]
        if hashlib.sha256(data).hexdigest()!=entry['sha256']:raise ValueError('Runtime fingerprint mismatch: '+name)
        files[name]=data
    target=args.output.resolve();target.mkdir(parents=True,exist_ok=False)
    for name,data in files.items():(target/name).write_bytes(data)
    (target/'runtime-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps(dict(commit=commit,files=len(files),output=str(target),verified=True)))

if __name__=='__main__':main()
