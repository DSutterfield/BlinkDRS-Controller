$ErrorActionPreference='Stop'
$p=$PSScriptRoot;$h='C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper'
& "$h/Control-Helper.ps1" -Action Stop|Out-Null
$end=(Get-Date).AddSeconds(80)
do{
 Start-Sleep -Seconds 1
 $s=Get-Content "$h/data/status.json" -Raw|ConvertFrom-Json
 if($s.state -eq 'stopped'){$s|ConvertTo-Json -Depth 6|Set-Content "$p/evidence/helper-stopped.json";exit 0}
}while((Get-Date)-lt$end)
throw 'Helper has not stopped; do not replace files'
