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

    prompt = f"""Summarize this Connecticut bill in clear plain language for a general audience.

Bill: {bill.get('number')} - {bill.get('title')}
Current status: {bill.get('status')}
Status date: {bill.get('status_date')}
Introduced: {bill.get('introduced')}
Sponsors: {sponsors or 'Unknown'}

Full action history (most recent last):
{json.dumps(bill.get('history', [])[-8:], indent=2) if bill.get('history') else 'None'}

Amendments ({len(amendments)}):
{json.dumps(amendments[:5], indent=2) if amendments else 'None'}

Recent votes:
{json.dumps(votes[:3], indent=2) if votes else 'None'}

Write:
1. A concise overall summary of what the bill does.
2. Explicitly state the final/current status (including if it was signed into law, vetoed, or failed).
3. Call out each amendment by introducer and whether it was adopted or rejected.
4. Note key votes if available.
Keep it factual and neutral. Under 400 words."""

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
                "temperature": 0.3,
                "max_tokens": 800,
            },
            timeout=60,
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
        if not bill.get("ai_summary") or bill.get("ai_summary", "").startswith("("):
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
