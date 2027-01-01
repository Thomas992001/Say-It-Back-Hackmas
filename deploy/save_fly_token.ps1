# Asks for a Fly Sprites token without showing it, and keeps it encrypted for your Windows user, outside this project.
$ErrorActionPreference = 'Stop'
$folder = Join-Path $HOME '.sayitback'
New-Item -ItemType Directory -Force -Path $folder | Out-Null
$token = Read-Host 'Paste the Fly token and press Enter (it will not show)' -AsSecureString
if ($token.Length -lt 100) { Write-Host 'That did not paste. Run this again, and paste with a right-click.'; exit 1 }
$token | ConvertFrom-SecureString | Set-Content -Encoding ascii -LiteralPath (Join-Path $folder 'fly.dpapi')
Write-Host 'Saved, encrypted. You can go back to the chat.'
