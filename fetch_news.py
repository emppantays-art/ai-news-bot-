#!/usr/bin/env python3
"""
AI News Bot – Debuggable summarization with Llama 3.2
Prints extracted article text preview so you can see what the LLM receives.
"""

import urllib.request
import json
import feedparser
import re
import hashlib
from datetime import datetime
import sys
import ssl
from html import unescape
import ollama
import argparse
from fpdf import FPDF
import requests
from bs4 import BeautifulSoup

# ---------- CONFIG ----------
RSS_FEEDS = [
    {"name": "TechCrunch AI", "url": "https://techcrunch.com/category/artificial-intelligence/feed/"},
    {"name": "Google AI Blog", "url": "https://feeds.feedburner.com/GoogleAIBlog-ArtificialIntelligence"},
    {"name": "Hugging Face Blog", "url": "https://huggingface.co/blog/feed.xml"},
]

HN_KEYWORDS = ["ai", "llm", "machine learning", "artificial intelligence", "gpt", "claude", "gemini"]
REQUEST_TIMEOUT = 15
MAX_ARTICLE_CHARS = 4000
SUMMARY_WORDS = 12
OLLAMA_MODEL = "llama3.2:3b"          # Better for short headlines

# Only skip truly useless domains (allow status pages if you want)
SKIP_DOMAINS = ['github.com', 'gitlab.com', 'youtube.com', 'twitter.com']

ctx = ssl.create_default_context()
session = requests.Session()
session.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})

# ---------- BETTER ARTICLE EXTRACTION ----------
def fetch_article_text(url, timeout=REQUEST_TIMEOUT):
    """Extract text from article with multiple fallbacks."""
    try:
        resp = session.get(url, timeout=timeout)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'lxml')
        
        # Remove noise
        for tag in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'form', '.ad', '#comments']):
            tag.decompose()
        
        # Method 1: Try to find article body
        for selector in ['article', 'main', '[role="main"]', '.post-content', '.entry-content', '.article-content']:
            content = soup.select_one(selector)
            if content:
                text = content.get_text(separator=' ', strip=True)
                if len(text) > 500:
                    break
        else:
            # Method 2: Take all paragraph text
            paragraphs = soup.find_all('p')
            text = ' '.join([p.get_text(strip=True) for p in paragraphs if len(p.get_text()) > 60])
        
        # Clean
        text = unescape(text)
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Limit length
        if len(text) > MAX_ARTICLE_CHARS:
            text = text[:MAX_ARTICLE_CHARS] + "..."
        
        # Debug: print preview
        print(f"      [DEBUG] Extracted text preview: {text[:200]}...")
        
        return text if len(text) > 200 else None
    except Exception as e:
        print(f"      [DEBUG] Fetch error: {e}")
        return None

def summarize_with_llm(text):
    """Use system prompt + user prompt for strict headline."""
    if not text or len(text.split()) < 20:
        return "Content too short."
    
    # System message to lock the role
    system_msg = "You are a headline writer. Output only a single sentence of 7-12 words that states the main news fact. Never add commentary or meta phrases."
    user_msg = f"Write a headline for this news article: {text[:2000]}"
    
    try:
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[
                {'role': 'system', 'content': system_msg},
                {'role': 'user', 'content': user_msg}
            ],
            options={'temperature': 0.3, 'num_predict': 30}   # Low temp, short output
        )
        summary = response['message']['content'].strip()
        # Cleanup
        summary = re.sub(r'^["\']|["\']$', '', summary)
        summary = re.sub(r'\s+', ' ', summary)
        # Truncate to 15 words max
        words = summary.split()
        if len(words) > 15:
            summary = ' '.join(words[:12]) + '...'
        return summary if len(words) >= 3 else "Summary failed."
    except Exception as e:
        return f"LLM error: {e}"

# ---------- FETCH HACKER NEWS ----------
def fetch_hacker_news():
    stories = []
    data = fetch_json("https://hacker-news.firebaseio.com/v0/topstories.json")
    if not data:
        return stories
    ids = data[:25]   # Limit to 25 for speed
    for sid in ids:
        item = fetch_json(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json")
        if not item or item.get("type") != "story" or not item.get("title"):
            continue
        title_lower = item["title"].lower()
        if not any(kw in title_lower for kw in HN_KEYWORDS):
            continue
        
        story_url = item.get("url")
        description = None
        
        if story_url:
            if any(skip in story_url for skip in SKIP_DOMAINS):
                description = "Skipped (non-news domain)"
            else:
                article_text = fetch_article_text(story_url)
                if article_text:
                    description = summarize_with_llm(article_text)
                else:
                    description = "Could not extract article text."
        # Fallback for self-posts
        if not description and item.get("text"):
            article_text = clean_html(item["text"])
            if len(article_text) > 100:
                description = summarize_with_llm(article_text)
            else:
                description = "Self-post content too short."
        if not description:
            description = f"Headline: {truncate_to_words(item['title'], SUMMARY_WORDS)}"
        
        stories.append({
            "source": "Hacker News",
            "title": item["title"],
            "description": description,
            "link": story_url or f"https://news.ycombinator.com/item?id={sid}",
            "score": item.get("score", 0),
            "published": datetime.fromtimestamp(item.get("time", 0)).strftime("%Y-%m-%d")
        })
    return stories

# ---------- FETCH RSS (same pattern, but keep it short) ----------
def fetch_rss():
    articles = []
    for feed in RSS_FEEDS:
        try:
            parsed = feedparser.parse(feed["url"])
            for entry in parsed.entries[:3]:
                link = entry.get("link")
                desc = None
                if link and not any(skip in link for skip in SKIP_DOMAINS):
                    article_text = fetch_article_text(link)
                    if article_text:
                        desc = summarize_with_llm(article_text)
                if not desc:
                    raw = entry.get("summary", "") or entry.get("description", "")
                    if raw:
                        raw_clean = clean_html(raw)
                        if len(raw_clean) > 100:
                            desc = summarize_with_llm(raw_clean)
                if not desc:
                    desc = f"RSS: {truncate_to_words(entry.get('title', ''), SUMMARY_WORDS)}"
                articles.append({
                    "source": feed["name"],
                    "title": entry.get("title", "No title"),
                    "description": desc,
                    "link": link or "",
                    "score": 0,
                    "published": entry.get("published", datetime.now().strftime("%Y-%m-%d"))
                })
        except Exception:
            pass
    return articles

# ---------- HELPERS (unchanged from before) ----------
def fetch_json(url, timeout=REQUEST_TIMEOUT):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as response:
            return json.loads(response.read().decode())
    except Exception:
        return None

def clean_html(raw_html):
    if not raw_html:
        return ""
    clean = re.sub(r'<[^>]+>', ' ', raw_html)
    clean = unescape(clean)
    clean = re.sub(r'\s+', ' ', clean).strip()
    return clean

def truncate_to_words(text, word_count=10):
    if not text:
        return ""
    words = text.split()
    if len(words) <= word_count:
        return text
    return ' '.join(words[:word_count]) + "..."

def clean_title(title):
    title = re.sub(r'[^\w\s]', '', title)
    title = re.sub(r'\b(the|and|of|to|for|in|on|with|by|a|an)\b', '', title, flags=re.I)
    return title.lower().strip()

def deduplicate(articles):
    unique = {}
    for art in articles:
        key = hashlib.md5(clean_title(art["title"]).encode()).hexdigest()
        if key not in unique or art["score"] > unique[key]["score"]:
            unique[key] = art
    return list(unique.values())

# ---------- PDF GENERATION ----------
class PDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 16)
        self.cell(0, 10, "AI News Report", ln=True, align="C")
        self.ln(5)
        self.set_font("Helvetica", "I", 10)
        self.cell(0, 10, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ln=True, align="C")
        self.ln(10)
    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 10, f"Page {self.page_no()}", align="C")

def save_to_pdf(lines, output_path):
    pdf = PDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "", 10)
    for line in lines:
        if not line.strip():
            pdf.ln(4)
            continue
        clean_line = re.sub(r'[📡🔍📰📝📄🔗📅✅❌⚠️→—]', '', line)
        clean_line = clean_line.strip()
        if clean_line:
            try:
                pdf.multi_cell(0, 5, clean_line.encode('latin-1', 'ignore').decode('latin-1'))
            except:
                pdf.multi_cell(0, 5, "[text]")
            pdf.ln(2)
    pdf.output(output_path)

# ---------- MAIN ----------
def get_top_2():
    print("Fetching Hacker News...")
    hn = fetch_hacker_news()
    print("Fetching RSS...")
    rss = fetch_rss()
    all_news = hn + rss
    if not all_news:
        return []
    unique = deduplicate(all_news)
    unique.sort(key=lambda x: x["score"], reverse=True)
    return unique[:2]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", help="Save output to PDF file")
    args = parser.parse_args()

    print("🔍 AI News Bot (debug mode – showing extracted text previews)\n")
    top = get_top_2()
    output_lines = []

    if not top:
        output_lines.append("❌ No news found.")
    else:
        output_lines.append("TOP 2 AI NEWS STORIES")
        output_lines.append("=" * 50)
        for i, item in enumerate(top, 1):
            output_lines.append(f"\n📌 STORY {i}")
            output_lines.append(f"Source: {item['source']}")
            output_lines.append(f"Title: {item['title']}")
            output_lines.append(f"Summary: {item['description']}")
            output_lines.append(f"Link: {item['link']}")
            output_lines.append(f"Date: {item['published']}")
            output_lines.append("-" * 50)

    if args.pdf:
        save_to_pdf(output_lines, args.pdf)
        print(f"\n✅ PDF saved to: {args.pdf}")
    else:
        for line in output_lines:
            print(line)