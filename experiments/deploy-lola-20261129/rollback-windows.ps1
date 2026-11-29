$ErrorActionPreference='Stop'
$p=$PSScriptRoot
$app='C:/Users/DanSu/source/repos/BlinkDRS/bin/Release/net10.0-windows'
$helper='C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper'
$status=Get-Content "$helper/data/status.json" -Raw|ConvertFrom-Json
if($status.state -ne 'stopped'){throw 'Stop helpers before restoring source'}
$before=Get-Content "$p/backup-windows/files.json" -Raw|ConvertFrom-Json -AsHashtable
foreach($n in $before.Keys){
 if($n.StartsWith('windows/')){$base=$app;$rel=$n.Substring(8)}elseif($n.StartsWith('helper/')){$base="$helper/versions/1.0.0";$rel=$n.Substring(7)}else{throw 'Unexpected path'}
 $dst=[IO.Path]::GetFullPath((Join-Path $base $rel));if(!$dst.StartsWith([IO.Path]::GetFullPath($base)+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Invalid target'}
 if($null -ne $before[$n]){Copy-Item -LiteralPath (Join-Path "$p/backup-windows" $n) -Destination $dst -Force}else{Remove-Item -LiteralPath $dst -ErrorAction SilentlyContinue}
}
Copy-Item -LiteralPath "$p/backup-windows/helper-config.json" -Destination "$helper/config.json" -Force
'Previous Windows files and helper configuration restored'
