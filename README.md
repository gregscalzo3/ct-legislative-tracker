# Connecticut Legislative Tracker

Daily-updated dashboard of Connecticut General Assembly bills for the **2026** and **2027** sessions.

- Dual tabs (2026 / 2027)
- Persistent JSON storage (`data/2026.json`, `data/2027.json`)
- LegiScan primary + Open States fallback
- AI summaries via Grok (xAI API)
- Designed for GitHub Pages + GitHub Actions

## Features
- Filter by chamber, sponsor, and status
- Search by number/title/sponsor
- Highlight bills with recent activity (last 14 days)
- Full action history timeline on detail view
- Amendments and votes
- AI-generated plain-language summaries
- Export filtered results to CSV
- Official CGA source links

## Setup

### 1. API Keys
- **LegiScan** (required for best data): free account at [legiscan.com](https://legiscan.com) → generate key
- **Open States** (fallback): free key from [openstates.org](https://openstates.org)
- **xAI / Grok** (for summaries): create an API key at [console.x.ai](https://console.x.ai)

### 2. GitHub Secrets
In your repository go to Settings → Secrets and variables → Actions and add:
- `LEGISCAN_API_KEY`
- `OPENSTATES_API_KEY` (optional)
- `XAI_API_KEY` (for Grok summaries)

### 3. Deploy to GitHub Pages
1. Push this folder to a GitHub repository.
2. Settings → Pages → Source: Deploy from a branch → `main` / `/site` (or move `index.html` to root).
3. The daily workflow will update the JSON files and commit them automatically.

### Local test
```bash
export LEGISCAN_API_KEY=...
export XAI_API_KEY=...
python scripts/update.py
python scripts/summarize.py
# Serve the site/ folder or open site/index.html
```

## Notes
- 2027 session expected to start ~January 6, 2027.
- Free API tiers are sufficient for one state.
- Always verify important details against the official CGA website (links are included).

## File Structure
```
data/2026.json
data/2027.json
scripts/update.py
scripts/summarize.py
site/index.html
.github/workflows/update.yml
```
