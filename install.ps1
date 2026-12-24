# Copies the skill to ~/.claude/skills/changes, which gives it the short name /changes.
$ErrorActionPreference = 'Stop'
python -c "import sys; sys.exit(sys.version_info < (3, 11))"
if ($LASTEXITCODE) { throw 'Python 3.11 or newer is required.' }
$source = Join-Path $PSScriptRoot 'skills\changes'
$target = Join-Path $HOME '.claude\skills\changes'
# Remove old scripts first, otherwise renamed files would stay behind.
if (Test-Path "$target\scripts") { Remove-Item "$target\scripts" -Recurse -Force }
New-Item -ItemType Directory -Force $target | Out-Null
Copy-Item "$source\*" $target -Recurse -Force
Get-ChildItem $target -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
Write-Host "Installed: $target"
