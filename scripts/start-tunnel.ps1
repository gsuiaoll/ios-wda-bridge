# Start the go-ios userspace tunnel (keep this window open).
# The tunnel agent listens on port 28100, NOT go-ios's default 60105.
param(
    [int]$AgentPort = 28100,
    [string]$IosExe = "ios"
)

$env:GO_IOS_AGENT_PORT = "$AgentPort"
Write-Host "GO_IOS_AGENT_PORT=$AgentPort"
Write-Host "Starting userspace tunnel... (Ctrl+C does NOT stop it on Windows; use Task Manager or stop-tunnel.ps1)"
& $IosExe tunnel start --userspace
