#!/usr/bin/env python3
"""
AI Summary Generator using Grok (xAI API)
"""

import json
import os
from pathlib import Path

try:
    import requests
except ImportError:
    print("Install requests: pip install requests")
    raise

DATA_DIR = Path(__file__).parent.parent / "data"
XAI_API_KEY = os.environ.get("XAI_API_KEY", "")
XAI_BASE = "https://api.x.ai/v1"
MODEL = "grok-3"  # or grok-4 / whatever is current


def generate_summary(bill: dict) -> str:
    if not XAI_API_KEY:
        return "(No XAI_API_KEY set — summary skipped)"

    sponsors = ", ".join(s.get("name", "") for s in bill.get("sponsors", [])[:5])
    amendments = bill.get("amendments", [])
    votes = bill.get("votes", [])
    history = bill.get("history", [])
    texts = bill.get("texts", [])

    # Pull a short excerpt of the bill text if available
    text_excerpt = ""
    for t in texts:
        body = t.get("doc") or t.get("text") or ""
        if body and len(body) > 100:
            text_excerpt = body[:1500]
            break

    prompt = f"""You are writing a clear, useful plain-language summary of a Connecticut bill for a general public audience. Be accurate and base your answer only on the data provided.

BILL: {bill.get('number')} — {bill.get('title')}
Sponsors: {sponsors or 'Unknown'}
Introduced: {bill.get('introduced')}

IMPORTANT: The "status" field below may be a numeric code or incomplete. Ignore it if it conflicts with the action history. Determine the true final outcome by reading the action history, especially the most recent entries. Look for phrases such as "Signed by Governor", "Became Public Act", "Vetoed", "Failed", "Died", etc.

Reported status field (may be unreliable): {bill.get('status')}
Status date: {bill.get('status_date')}

ACTION HISTORY (most recent last):
{json.dumps(history[-12:], indent=2) if history else 'None'}

AMENDMENTS:
{json.dumps(amendments[:6], indent=2) if amendments else 'None'}

KEY VOTES:
{json.dumps(votes[:4], indent=2) if votes else 'None'}

BILL TEXT EXCERPT (if available):
{text_excerpt or 'Not available'}

Write a structured summary with these sections:

**What the bill does**
2–4 sentences explaining the bill’s purpose, main provisions, and what it changes. Be specific.

**Impacts and implications**
1–3 sentences on who is affected and practical effects (if the text or title makes this clear). Stay factual.

**Amendments**
Briefly note any significant amendments, who offered them, and whether they were adopted.

**Final status**
State the actual outcome in plain language (e.g., “Signed into law by the Governor on [date] and became Public Act XX-XX”, “Passed the House but died in the Senate”, “Vetoed”, etc.). Do not use numeric status codes. If the history shows it was signed, say so clearly.

Keep the whole summary under 450 words, neutral, and useful to someone who has not read the bill."""

    try:
        r = requests.post(
            f"{XAI_BASE}/chat/completions",
            headers={
                "Authorization": f"Bearer {XAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                "max_tokens": 1000,
            },
            timeout=90,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"(Summary generation failed: {e})"


def update_summaries(year: int):
    path = DATA_DIR / f"{year}.json"
    if not path.exists():
        return
    with open(path) as f:
        data = json.load(f)

    changed = False
    for bill in data.get("bills", []):
        # Force regeneration of all summaries so the improved prompt is applied
        bill["ai_summary"] = generate_summary(bill)
        changed = True
        print(f"  Summarized {bill.get('number')}")

    if changed:
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        print(f"Updated summaries for {year}")


if __name__ == "__main__":
    for year in (2026, 2027):
        update_summaries(year)
