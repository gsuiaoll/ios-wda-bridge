# Start the WebDriverAgent test runner in the background.
#
# Find the signed bundle id with:  ios apps | findstr /i WebDriverAgent
# It looks like com.facebook.WebDriverAgentRunner.xctrunner.<TEAMID>
param(
    [Parameter(Mandatory = $true)]
    [string]$BundleId,
    [string]$XctestConfig = "WebDriverAgentRunner.xctest",
    [int]$AgentPort = 28100,
    [string]$IosExe = "ios",
    [string]$LogPath = "runwda.log"
)

$env:GO_IOS_AGENT_PORT = "$AgentPort"
$p = Start-Process -FilePath $IosExe `
    -ArgumentList @(
        "runwda",
        "--bundleid=$BundleId",
        "--testrunnerbundleid=$BundleId",
        "--xctestconfig=$XctestConfig"
    ) `
    -RedirectStandardOutput $LogPath `
    -RedirectStandardError "$LogPath.err" `
    -WindowStyle Hidden -PassThru

Write-Host "runwda pid=$($p.Id)"
Write-Host "Waiting for WDA to answer on http://127.0.0.1:8100/status ..."
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 2
    try {
        $r = Invoke-RestMethod -Uri "http://127.0.0.1:8100/status" -TimeoutSec 5
        if ($r.value.ready) {
            Write-Host "WDA is ready."
            return
        }
    } catch { }
}
Write-Warning "WDA did not answer within 60s. Check $LogPath and $LogPath.err."
