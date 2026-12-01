# Kill a wedged WebDriverAgent runner (and its test bundle) without touching
# the tunnel process or the port forwards.
param([string]$BundleId)

$procs = Get-CimInstance Win32_Process -Filter "Name='ios.exe'" |
    Where-Object { $_.CommandLine -match "runwda" }
if (-not $procs) {
    Write-Host "No runwda process found."
} else {
    $procs | ForEach-Object {
        Write-Host "Stopping runwda pid=$($_.ProcessId)"
        Stop-Process -Id $_.ProcessId -Force
    }
}

if ($BundleId) {
    $env:GO_IOS_AGENT_PORT = "28100"
    & ios kill $BundleId 2>$null
}
Write-Host "Done. Start it again with start-wda.ps1."
