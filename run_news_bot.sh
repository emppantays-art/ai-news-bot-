#!/bin/bash
OUTPUT_DIR="$HOME/Desktop/news"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
PDF_FILE="${OUTPUT_DIR}/ai_news_${TIMESTAMP}.pdf"

mkdir -p "$OUTPUT_DIR"

echo "📡 Starting AI News Bot (full article extraction + strict LLM)..."
echo "⏳ This takes 1-2 minutes per news item..."
echo ""

cd "$(dirname "$0")"
uv run fetch_news.py --pdf "$PDF_FILE"

echo ""
echo "✅ PDF saved to: $PDF_FILE"
open "$PDF_FILE" 2>/dev/null || echo "   (PDF created, but could not auto-open)"