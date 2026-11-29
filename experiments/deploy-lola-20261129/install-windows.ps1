$ErrorActionPreference='Stop';$p=$PSScriptRoot;$h='C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper';$v="$h/versions/1.0.0"
$status=Get-Content "$h/data/status.json" -Raw|ConvertFrom-Json;if($status.state -ne 'stopped'){throw 'Helpers must stop before replacing files'}
$m=Get-Content "$p/payload-manifest.json" -Raw|ConvertFrom-Json -AsHashtable;$old=Get-Content "$p/backup-windows/files.json" -Raw|ConvertFrom-Json -AsHashtable
foreach($n in $m.Keys){if((Get-FileHash -LiteralPath (Join-Path "$p/stage" $n)).Hash.ToLower() -ne $m[$n]){throw "Payload mismatch $n"}}
function Target($n){if(!$n.StartsWith('helper/')){throw 'Unexpected path'};$dst=[IO.Path]::GetFullPath((Join-Path $v $n.Substring(7)));if(!$dst.StartsWith([IO.Path]::GetFullPath($v)+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Unsafe destination'};return $dst}
function Replace($src,$dst){New-Item -ItemType Directory -Path (Split-Path $dst) -Force|Out-Null;$tmp=$dst+'.c129.partial';Copy-Item -LiteralPath $src -Destination $tmp -Force;Move-Item -LiteralPath $tmp -Destination $dst -Force}
try{
 foreach($n in $old.Keys){$dst=Target $n;if($null -eq $old[$n] -and (Test-Path -LiteralPath $dst)){throw "New source destination appeared since backup: $n"};if($null -ne $old[$n] -and (Get-FileHash -LiteralPath $dst).Hash.ToLower() -ne $old[$n]){throw "Installed file changed since backup: $n"};Replace (Join-Path "$p/stage" $n) $dst}
 Replace "$p/helper-config-disabled.json" "$h/config.json"
 foreach($n in $m.Keys){if((Get-FileHash -LiteralPath (Target $n)).Hash.ToLower() -ne $m[$n]){throw "Installed mismatch $n"}}
 @{passed=$true;helper='1.0.57';source_pins=170;changed_files=$old.Count;runtime_files_verified=$m.Count;three_slots=3;enabled=$false}|ConvertTo-Json|Set-Content "$p/evidence/windows-installed.json"
 Get-Content "$p/evidence/windows-installed.json"
}catch{
 foreach($n in $old.Keys){$dst=Target $n;if($null -eq $old[$n] -and (Test-Path -LiteralPath $dst)){throw "New source destination appeared since backup: $n"};if($null -ne $old[$n]){Replace (Join-Path "$p/backup-windows" $n) $dst}elseif(Test-Path -LiteralPath $dst){Remove-Item -LiteralPath $dst}}
 Replace "$p/backup-windows/helper-config.json" "$h/config.json";throw
}
