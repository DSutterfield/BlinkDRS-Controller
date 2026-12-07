"""Export the verified Pi runtime from Git without changing a running service.

python tools/export_pinned_runtime.py --revision deployed-pi-1.2.136-20261207 --output <new-folder>
Models, credentials, databases and machine settings are intentionally external.
"""
from pathlib import Path
import argparse,subprocess,json,hashlib,re

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision',default='deployed-pi-1.2.136-20261207')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();repo=Path(__file__).resolve().parents[1]
    def git(*values):return subprocess.check_output(['git','-C',str(repo),*values])
    commit=git('rev-parse','--verify',args.revision+'^{commit}').decode().strip()
    if not re.fullmatch('[a-f0-9]{40,64}',commit):raise ValueError('Invalid revision')
    manifest=json.loads(git('show',commit+':deployments/2026-12-07/pi-runtime.json'))
    files={}
    for name,entry in manifest['files'].items():
        if Path(name).name!=name or name in('.','..'):raise ValueError('Invalid runtime filename')
        data=git('show',commit+':'+name)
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
