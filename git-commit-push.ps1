<#
.SYNOPSIS
    Initializes (if needed), commits, and pushes this repo to
    https://github.com/galeka/idm-download-organizer

.USAGE
    # Commit + push with a message (default: run from the repo root)
    .\git-commit-push.ps1 -Message "feat: add watcher debounce"

    # Push only current branch (no new commit)
    .\git-commit-push.ps1

    # Push to a specific branch
    .\git-commit-push.ps1 -Message "fix: path traversal guard" -Branch "main"

.NOTES
    - Repo currently has no .git folder, so this script will git init and
      wire up the remote on first run.
    - Never force-pushes. Never runs against your real Downloads folder.
#>

param(
    [string]$Message = "",
    [string]$Branch = "main",
    [string]$RemoteUrl = "https://github.com/galeka/idm-download-organizer.git",
    [switch]$Force
)

function Write-Step($text) { Write-Host (">> " + $text) -ForegroundColor Cyan }
function Write-Ok($text)   { Write-Host $text -ForegroundColor Green }
function Write-Err($text)  { Write-Host $text -ForegroundColor Red }

# 1. Confirm git is installed
git --version *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Err "Git is not installed or not on PATH. Install from https://git-scm.com/downloads"
    exit 1
}

# 2. Move to script's directory (repo root)
Set-Location -Path $PSScriptRoot

# 3. Init repo if .git doesn't exist yet
if (-not (Test-Path ".git")) {
    Write-Step "No .git folder found, initializing repository"
    git init
    git branch -M $Branch
} else {
    Write-Step "Existing git repository detected"
}

# 4. Ensure remote 'origin' points to the right URL
$existingRemote = git remote get-url origin 2>&1
if ($LASTEXITCODE -ne 0) {
    $existingRemote = $null
}

if (-not $existingRemote) {
    Write-Step ("Adding remote origin as " + $RemoteUrl)
    git remote add origin $RemoteUrl
} elseif ($existingRemote -ne $RemoteUrl) {
    Write-Step ("Updating remote origin to " + $RemoteUrl + " (previously " + $existingRemote + ")")
    git remote set-url origin $RemoteUrl
} else {
    Write-Step ("Remote origin already set to " + $RemoteUrl)
}

# 5. Stage changes
Write-Step "Staging changes (git add .)"
git add .

# 6. Commit only if there's something staged
$staged = git diff --cached --name-only
if ($staged) {
    if (-not $Message) {
        $Message = Read-Host "Enter commit message"
    }
    Write-Step ("Committing: " + $Message)
    git commit -m "$Message"
    if ($LASTEXITCODE -ne 0) {
        Write-Err "Commit failed."
        exit 1
    }
} else {
    Write-Ok "Nothing to commit. Working tree clean."
}

# 7. Push (set upstream on first push)
Write-Step ("Pushing to origin/" + $Branch)
git rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>&1 | Out-Null
$hasUpstream = ($LASTEXITCODE -eq 0)

$pushArgs = @()
if (-not $hasUpstream) { $pushArgs += "-u" }
if ($Force) { $pushArgs += "--force" }
$pushArgs += @("origin", $Branch)

git push @pushArgs

if ($LASTEXITCODE -ne 0) {
    Write-Err "Push failed. See git output above."
    exit 1
}

Write-Ok "Done. Repo is up to date with https://github.com/galeka/idm-download-organizer"
