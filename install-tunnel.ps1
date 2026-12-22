Set-Location -LiteralPath $PSScriptRoot
$ErrorActionPreference='Stop'
$asset=(Invoke-RestMethod 'https://api.github.com/repos/cloudflare/cloudflared/releases/latest').assets | Where-Object name -eq 'cloudflared-windows-amd64.exe'
if ($asset.digest -notmatch '^sha256:[0-9a-f]{64}$' -or $asset.browser_download_url -notlike 'https://github.com/cloudflare/cloudflared/releases/download/*') {throw 'Missing expected digest'}
$file='.venv\Scripts\cloudflared.exe'
Invoke-WebRequest $asset.browser_download_url -OutFile "$file.download"
if ("sha256:$((Get-FileHash "$file.download").Hash)" -ne $asset.digest){throw 'Digest mismatch'}
Move-Item -LiteralPath "$file.download" -Destination $file -Force
Write-Output "Verified Cloudflare tunnel client."
