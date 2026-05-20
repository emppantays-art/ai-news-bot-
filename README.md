AI News Bot – Local LLM News Summarizer

Fetches top AI news from Hacker News and RSS feeds, extracts full article text, and summarizes it using a local LLM (Phi-4 Mini or Llama 3.2). Outputs a clean PDF report with the top 2 stories.

## Features

- Fetches AI-related stories from Hacker News + 3 RSS feeds
- Downloads full article content (bypasses paywalls/simple blockers)
- Uses Ollama + a local LLM for 7–12 word headline‑style summaries
- Outputs a clean PDF to `~/Desktop/news/` with timestamps
- Can be scheduled daily via `cron`

## Requirements

- macOS (or Linux/Windows with minor adjustments)
- Python 3.11+
- [Ollama](https://ollama.com) installed and running
- One local model: `llama3.2:3b` or `phi4-mini:3.8b`

## Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/ai-news-bot.git
   cd ai-news-bot
# Install dependencies (using uv – recommended)
bash
brew install uv          # if not already
uv sync
Or using pip:
bash
pip install -r requirements.txt
# Pull the LLM (if using Ollama)
bash
ollama pull llama3.2:3b
# Make the shell script executable
bash
chmod +x run_news_bot.sh
# Usage

# Manual run

bash
./run_news_bot.sh
This will generate a PDF on your Desktop (~/Desktop/news/ai_news_YYYYMMDD_HHMMSS.pdf).

# Run only in terminal (no PDF)

bash
uv run fetch_news.py
# Run with custom PDF path

bash
uv run fetch_news.py --pdf /custom/path/report.pdf
# Automation (daily at 9 AM)

Add a cron job:

bash
crontab -e
Insert:

text
0 9 * * * /Users/yourusername/Desktop/ai-news-bot/run_news_bot.sh
# Configuration

Edit fetch_news.py to:

Change RSS feeds (add/remove in RSS_FEEDS)
Adjust summary length (SUMMARY_WORDS)
Switch between LLM models (OLLAMA_MODEL)
Skip certain domains (SKIP_DOMAINS)
# Troubleshooting

Blank PDF: Run uv run fetch_news.py without --pdf to see terminal output. Check that Ollama is running (ollama ps).
Bad summaries: The extracted article text may be poor. The script prints a debug preview – check if it contains actual news content.
Ollama not found: Ensure the Ollama server is running (ollama serve in a separate terminal).