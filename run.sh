#!/bin/bash
# Proper way to run pikaraoke with fresh code

cd /Users/raunakjoneja/Documents/Work/Projects/Karaoke/pikaraoke

echo "Clearing Python cache..."
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null
find . -name "*.pyc" -delete 2>/dev/null

echo "Starting pikaraoke..."
echo "================================"

# Run as a module (proper way)
export PYTHONDONTWRITEBYTECODE=1
python3.10 -m pikaraoke.app "$@"
