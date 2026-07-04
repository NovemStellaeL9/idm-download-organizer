<#
.SYNOPSIS
    Cuts a release: commits the changelog, tags the repo, pushes the tag,
    and (if the GitHub CLI is installed and authenticated) publishes a
    GitHub Release using that changelog section as the notes.

.USAGE
    .\release.ps1                  # reads version from pyproject.toml
    .\release.ps1 -Version 0.4.0   # override explicitly

.NOTES
    - Expects CHANGELOG.md to already have a "## [X.Y.Z] - YYYY-MM-DD"
      section for the version being released (see Keep a Changelog format).
    - Does not build the EXE. Run scripts\build_exe_windows.bat separately
      and attach the artifact to the release on GitHub if you want one.
    - Never force-pushes tags. If the tag already exists, the script stops.
#>

param(
    [string]$Version = "",
    [string]$RemoteUrl = "https://github.com/galeka/idm-download-organizer.git"
)

function Write-Step($text) { Write-Host (">> " + $text) -ForegroundColor Cyan }
function Write-Ok($text)   { Write-Host $text -ForegroundColor Green }
function Write-Err($text)  { Write-Host $text -ForegroundColor Red }

Set-Location -Path $PSScriptRoot

# 1. Confirm git is installed
git --version *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Err "Git is not installed or not on PATH."
    exit 1
}

# 2. Resolve version from pyproject.toml if not given
if (-not $Version) {
    $pyproject = Get-Content "pyproject.toml" -Raw
    if ($pyproject -match 'version\s*=\s*"([^"]+)"') {
        $Version = $Matches[1]
    } else {
        Write-Err "Could not find a version in pyproject.toml. Pass -Version explicitly."
        exit 1
    }
}
$Tag = "v$Version"
Write-Step ("Releasing " + $Tag)

# 3. Extract the matching CHANGELOG.md section for the release notes
$changelog = Get-Content "CHANGELOG.md"
$startIndex = -1
$endIndex = $changelog.Count
for ($i = 0; $i -lt $changelog.Count; $i++) {
    if ($changelog[$i] -match ("^## \[" + [regex]::Escape($Version) + "\]")) {
        $startIndex = $i + 1
        for ($j = $startIndex; $j -lt $changelog.Count; $j++) {
            if ($changelog[$j] -match '^## \[') {
                $endIndex = $j
                break
            }
        }
        break
    }
}

if ($startIndex -eq -1) {
    Write-Err ("No '## [" + $Version + "]' section found in CHANGELOG.md. Add one before releasing.")
    exit 1
}

$notes = ($changelog[$startIndex..($endIndex - 1)] -join "`n").Trim()
if (-not $notes) {
    Write-Err ("CHANGELOG.md section for " + $Version + " is empty.")
    exit 1
}

# 4. Bail out early if the tag already exists locally or on the remote
git rev-parse $Tag *> $null
if ($LASTEXITCODE -eq 0) {
    Write-Err ("Tag " + $Tag + " already exists locally. Bumping version? Update pyproject.toml and CHANGELOG.md first.")
    exit 1
}

# 5. Stage and commit any pending changes (e.g. the changelog edit)
git add .
$staged = git diff --cached --name-only
if ($staged) {
    Write-Step ("Committing release prep for " + $Tag)
    git commit -m ("chore(release): " + $Tag)
    if ($LASTEXITCODE -ne 0) {
        Write-Err "Commit failed."
        exit 1
    }
    git push origin main
    if ($LASTEXITCODE -ne 0) {
        Write-Err "Push of main failed. Resolve before tagging."
        exit 1
    }
} else {
    Write-Ok "Nothing new to commit before tagging."
}

# 6. Create and push an annotated tag
Write-Step ("Creating annotated tag " + $Tag)
$notesFile = New-TemporaryFile
Set-Content -Path $notesFile -Value $notes -NoNewline
git tag -a $Tag -F $notesFile

Write-Step ("Pushing tag " + $Tag)
git push origin $Tag
if ($LASTEXITCODE -ne 0) {
    Write-Err "Tag push failed."
    Remove-Item $notesFile -ErrorAction SilentlyContinue
    exit 1
}

# 7. Publish a GitHub Release if `gh` is available and authenticated
$ghAvailable = Get-Command gh -ErrorAction SilentlyContinue
if ($ghAvailable) {
    gh auth status *> $null
    if ($LASTEXITCODE -eq 0) {
        Write-Step ("Creating GitHub Release " + $Tag + " via gh CLI")
        gh release create $Tag --title $Tag --notes-file $notesFile --repo "galeka/idm-download-organizer"
        if ($LASTEXITCODE -ne 0) {
            Write-Err "gh release create failed. You can still create it manually (see URL below)."
        } else {
            Write-Ok ("GitHub Release " + $Tag + " published.")
        }
    } else {
        Write-Step "gh CLI found but not authenticated (run 'gh auth login'). Skipping automatic release creation."
    }
} else {
    Write-Step "gh CLI not found. Skipping automatic release creation."
}

Remove-Item $notesFile -ErrorAction SilentlyContinue

$releaseUrl = "https://github.com/galeka/idm-download-organizer/releases/new?tag=" + $Tag
Write-Ok ("Done. If no GitHub Release was created automatically, create one here: " + $releaseUrl)
