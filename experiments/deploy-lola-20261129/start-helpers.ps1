$ErrorActionPreference='Stop'
$p=$PSScriptRoot;$h='C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper'
$cfg=Get-Content "$h/config.json" -Raw|ConvertFrom-Json
if($cfg.version -ne '1.0.57' -or $cfg.enabled -or $cfg.max_slots -ne 3){throw 'Unexpected paused helper configuration'}
& "$h/Control-Helper.ps1" -Action Start|Out-Null
$began=Get-Date;$end=$began.AddSeconds(120)
function All-ModelsReady {
 foreach($slot in 1..3) {
  $line=Get-Content -LiteralPath "$h/data/logs/slot-$slot.log" -Tail 100 | Where-Object { $_ -match ' INFO Ready: slot ' } | Select-Object -Last 1
  if(!$line){return $false}
  $at=[DateTime]::ParseExact($line.Substring(0,19),'yyyy-MM-dd HH:mm:ss',[Globalization.CultureInfo]::InvariantCulture)
  if($at -lt $began.AddSeconds(-2)){return $false}
 }
 return $true
}
do{
 Start-Sleep -Seconds 1
 $s=Get-Content "$h/data/status.json" -Raw|ConvertFrom-Json
 if($s.version -eq '1.0.57' -and $s.state -eq 'running' -and @($s.slots.psobject.Properties).Count -eq 3 -and $s.slots.'1'.alive -and $s.slots.'2'.alive -and $s.slots.'3'.alive -and (All-ModelsReady)){$s|ConvertTo-Json -Depth 6|Set-Content "$p/evidence/helpers-restarted.json";@{passed=$true;three_models_ready=$true;started=$began.ToString('o')}|ConvertTo-Json|Set-Content "$p/evidence/models-ready.json";$s|ConvertTo-Json -Depth 6;exit 0}
}while((Get-Date)-lt$end)
throw 'Three PC slots did not start; inspect logs and rollback if needed'
