#!/bin/bash

# Git Push Script
# Usage: ./push.sh [branch] [message]
# If no branch specified, pushes current branch
# If message provided, creates a commit with that message first

set -e

BRANCH="${1:-.}"
MESSAGE="${2:-}"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${YELLOW}Git Push Script${NC}"
echo "================"

# Check if we're in a git repo
if ! git rev-parse --git-dir > /dev/null 2>&1; then
    echo -e "${RED}Error: Not in a git repository${NC}"
    exit 1
fi

# Get current branch if not specified
if [ "$BRANCH" = "." ]; then
    BRANCH=$(git rev-parse --abbrev-ref HEAD)
    echo "Using current branch: $BRANCH"
fi

# Commit changes if message provided
if [ -n "$MESSAGE" ]; then
    echo -e "${YELLOW}Adding changes...${NC}"
    git add .
    echo -e "${YELLOW}Creating commit: $MESSAGE${NC}"
    git commit -m "$MESSAGE"
fi

# Check for unpushed commits
COMMITS_AHEAD=$(git rev-list --count @{u}.. 2>/dev/null || echo "0")
if [ "$COMMITS_AHEAD" -eq 0 ]; then
    echo -e "${YELLOW}No commits to push${NC}"
    exit 0
fi

# Show commits to be pushed
echo -e "${YELLOW}Commits to push:${NC}"
git log @{u}.. --oneline

# Confirm push
echo ""
read -p "Push to origin/$BRANCH? (y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Push cancelled"
    exit 0
fi

# Push
echo -e "${YELLOW}Pushing to origin/$BRANCH...${NC}"
git push origin "$BRANCH"
echo -e "${GREEN}Push successful!${NC}"
