# Lends the saved Fly token to deploy/sprite.py, then drops it.
$ErrorActionPreference = 'Stop'
$saved = (Get-Content -Raw -LiteralPath (Join-Path $HOME '.sayitback/fly.dpapi')).Trim() | ConvertTo-SecureString
$env:SPRITES_TOKEN = [System.Net.NetworkCredential]::new('', $saved).Password
$env:PYTHONUTF8 = '1'
try { & python (Join-Path $PSScriptRoot 'sprite.py') @args; exit $LASTEXITCODE }
finally { Remove-Item Env:SPRITES_TOKEN }
