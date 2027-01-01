param([switch]$Once,[switch]$PublishDemo)
$ErrorActionPreference="Stop"
$opts=@()
if($Once){$opts+="--once"}
if($PublishDemo -and !$Once){$opts+="--publish-demo"}
$mutex=[Threading.Mutex]::new($false,"Local\OpenClawBtcCouncil")
if(!$mutex.WaitOne(0)){throw "Review is already running"}
try {
  $env:OLLAMA_API_KEY=[Net.NetworkCredential]::new("",(Get-Content "$HOME/.openclaw/ollama.dpapi"|ConvertTo-SecureString)).Password
  & "$HOME/.openclaw-intelligence/venv/Scripts/python.exe" "$PSScriptRoot/bridge.py" @opts
} finally {
  Remove-Item Env:OLLAMA_API_KEY -ErrorAction SilentlyContinue
  $mutex.ReleaseMutex()
  $mutex.Dispose()
}
