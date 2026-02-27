#!/bin/bash

# Discord Archiver - Installer
# ===========================

set -e # Exit on error

# Text colors
RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}==================================================${NC}"
echo -e "${BLUE}       Discord Archiver - Installation Shell       ${NC}"
echo -e "${BLUE}==================================================${NC}"

# 1. Check for Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Error: python3 is not installed.${NC}"
    exit 1
fi

# 2. Create Virtual Environment
if [ ! -d ".venv" ]; then
    echo -e "${BLUE}Creating virtual environment...${NC}"
    python3 -m venv .venv
fi

# 3. Install Dependencies
echo -e "${BLUE}Installing dependencies...${NC}"
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 4. Interactive Configuration & DB Setup
# We'll use a python script for the interactive part to reuse our environment logic
echo -e "${BLUE}Starting configuration wizard...${NC}"
python3 scripts/setup.py --interactive

echo -e ""
echo -e "${GREEN}==================================================${NC}"
echo -e "${GREEN}        Installation complete!                   ${NC}"
echo -e "${GREEN}==================================================${NC}"
echo -e "You can now run the archiver with: ${BLUE}python3 main.py${NC}"
echo -e ""
