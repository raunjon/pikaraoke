#!/bin/bash
# Clear Python cache to force reload of code changes

echo "Clearing Python bytecode cache..."
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null
find . -name "*.pyc" -delete 2>/dev/null
echo "✓ Cache cleared!"
echo ""
echo "Now restart pikaraoke to load fresh code:"
echo "  poetry run pikaraoke"
