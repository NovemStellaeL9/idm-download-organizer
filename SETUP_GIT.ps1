# PowerShell script to complete git setup and push to GitHub
# Run this script in the project directory

Write-Host "Setting up Git repository..." -ForegroundColor Green

# Extract git folder from archive (if using archive method)
# tar -xzf git-setup.tar.gz

# Verify git is working
git status
if ($LASTEXITCODE -eq 0) {
    Write-Host "Git repository ready!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Remote configured:" -ForegroundColor Cyan
    git remote -v
    Write-Host ""
    Write-Host "To push your code to GitHub, run:" -ForegroundColor Yellow
    Write-Host "git push -u origin main" -ForegroundColor White
    Write-Host ""
    Write-Host "Note: You may be prompted to authenticate with GitHub (PAT or OAuth)" -ForegroundColor Cyan
} else {
    Write-Host "Error: Git not properly initialized" -ForegroundColor Red
    Write-Host "Please check the .git folder extraction" -ForegroundColor Yellow
}
