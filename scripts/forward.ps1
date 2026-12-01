# Forward host ports to the device (WDA listens on device port 8100).
# Re-run this after unplugging the phone or restarting the tunnel.
param(
    [int]$WdaPort = 8100,
    [int]$AgentPort = 28100,
    [string]$IosExe = "ios"
)

$env:GO_IOS_AGENT_PORT = "$AgentPort"

$existing = Get-CimInstance Win32_Process -Filter "Name='ios.exe'" |
    Where-Object { $_.CommandLine -match "forward\s+$WdaPort" }
if ($existing) {
    Write-Host "Stopping stale forward on $WdaPort ..."
    $existing | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Start-Sleep -Seconds 1
}

Start-Process -FilePath $IosExe -ArgumentList @("forward", "$WdaPort", "$WdaPort") `
    -WindowStyle Hidden
Write-Host "Forwarding 127.0.0.1:$WdaPort -> device:$WdaPort"
Start-Sleep -Seconds 2
try {
    $r = Invoke-RestMethod -Uri "http://127.0.0.1:$WdaPort/status" -TimeoutSec 5
    Write-Host "WDA state: $($r.value.state) ready=$($r.value.ready)"
} catch {
    Write-Warning "No answer on :$WdaPort yet. Is runwda running and the phone unlocked?"
}
