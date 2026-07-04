# Git Setup Instructions

Your project is ready to be pushed to GitHub! Here's what to do:

## Prerequisites

- Git installed on your system ([download here](https://git-scm.com/downloads) if needed)
- GitHub account with access to `https://github.com/galeka/idm-download-organizer`
- Personal Access Token (PAT) or SSH key configured for GitHub authentication

## Quick Start

### Option 1: If you have WSL/Git Bash

1. Open Git Bash in your project directory
2. Run:
   ```bash
   cd D:\Project\Git\idm-download-organizer-main
   # Extract the git setup archive
   tar -xzf git-setup.tar.gz
   # Verify the setup
   git status
   # Push to GitHub
   git push -u origin main
   ```

### Option 2: Using PowerShell/Command Prompt

1. Extract the `git-setup.tar.gz` file to the project root
   - Use 7-Zip, WinRAR, or Windows' built-in tar command (Windows 10+)
   - The archive contains the `.git` folder - extract it to your project directory

2. Open Command Prompt or PowerShell in the project directory

3. Verify git is working:
   ```
   git status
   ```

4. Push to GitHub:
   ```
   git push -u origin main
   ```

   When prompted, enter your GitHub credentials (PAT or password)

## Repository Status

- **Default Branch**: `main`
- **Remote URL**: `https://github.com/galeka/idm-download-organizer.git`
- **Files Committed**: All project files are already staged and committed
- **Commit Message**: "Initial commit"

## Troubleshooting

### If you get "permission denied" errors:
- Make sure the `.git` folder is properly extracted with all contents
- Check that you have write permissions in the project directory

### If you get authentication errors:
- For HTTPS: Use a Personal Access Token (PAT) instead of your password
  - [Create a PAT here](https://github.com/settings/tokens)
- For SSH: Make sure your SSH key is added to your GitHub account
  - [SSH key setup guide](https://docs.github.com/en/authentication/connecting-to-github-with-ssh)

### If the remote URL is wrong:
```
git remote -v  # View current remote
git remote set-url origin https://github.com/galeka/idm-download-organizer.git  # Fix URL
```

## After First Push

Once successfully pushed, you can:

- Clone elsewhere: `git clone https://github.com/galeka/idm-download-organizer.git`
- Make changes locally: `git add .` → `git commit -m "message"` → `git push`
- Create branches: `git checkout -b feature-name`
- Create pull requests on GitHub

## Questions?

Refer to the [Git documentation](https://git-scm.com/doc) or [GitHub documentation](https://docs.github.com)
