#!/usr/bin/env python3
"""
Connecticut Legislative Tracker - Data Updater
Primary: LegiScan
Fallback: Open States
"""

import json
import os
import time
from datetime import datetime
from pathlib import Path

try:
    import requests
except ImportError:
    print("Install requests: pip install requests")
    raise

DATA_DIR = Path(__file__).parent.parent / "data"
LEGISCAN_API_KEY = os.environ.get("LEGISCAN_API_KEY", "")
OPENSTATES_API_KEY = os.environ.get("OPENSTATES_API_KEY", "")

CT_STATE = "CT"


def load_json(year: int) -> dict:
    path = DATA_DIR / f"{year}.json"
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return {
        "session": str(year),
        "year": year,
        "status": "upcoming" if year >= 2027 else "adjourned",
        "last_updated": None,
        "bills": [],
    }


def save_json(year: int, data: dict):
    data["last_updated"] = datetime.utcnow().isoformat() + "Z"
    path = DATA_DIR / f"{year}.json"
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"Saved {path}")


def fetch_legiscan_session(year: int) -> list:
    if not LEGISCAN_API_KEY:
        return []
    url = "https://api.legiscan.com/"
    params = {"key": LEGISCAN_API_KEY, "op": "getSessionList", "state": CT_STATE}
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    sessions = r.json().get("sessions", [])

    session_id = None
    for s in sessions:
        if str(year) in str(s.get("year_start", "")) or str(year) in str(s.get("session_name", "")):
            session_id = s.get("session_id")
            break
    if not session_id:
        return []

    params = {"key": LEGISCAN_API_KEY, "op": "getMasterList", "id": session_id}
    r = requests.get(url, params=params, timeout=60)
    r.raise_for_status()
    master = r.json().get("masterlist", {})
    bills = list(master.values()) if isinstance(master, dict) else master
    print(f"LegiScan: {len(bills)} bills for {year}")
    return bills


def fetch_legiscan_bill_text(doc_id: int) -> str:
    """Fetch full text body for a document via LegiScan getBillText."""
    if not LEGISCAN_API_KEY or not doc_id:
        return ""
    url = "https://api.legiscan.com/"
    params = {"key": LEGISCAN_API_KEY, "op": "getBillText", "id": doc_id}
    try:
        r = requests.get(url, params=params, timeout=30)
        r.raise_for_status()
        text_data = r.json().get("text", {})
        # Prefer plain text; fall back to other fields
        return text_data.get("doc") or text_data.get("text") or ""
    except Exception as e:
        print(f"  Text fetch failed for doc {doc_id}: {e}")
        return ""


def enrich_texts(texts: list) -> list:
    """Attach full text body to each text/amendment entry that has a doc_id."""
    enriched = []
    for t in texts or []:
        doc_id = t.get("doc_id") or t.get("text_id")
        if doc_id and not t.get("doc") and not t.get("text"):
            body = fetch_legiscan_bill_text(doc_id)
            if body:
                t = dict(t)
                t["doc"] = body
            time.sleep(0.2)
        enriched.append(t)
    return enriched


def fetch_openstates_session(year: int) -> list:
    if not OPENSTATES_API_KEY:
        return []
    url = "https://v3.openstates.org/bills"
    headers = {"X-API-KEY": OPENSTATES_API_KEY}
    params = {
        "jurisdiction": "Connecticut",
        "session": str(year),
        "per_page": 100,
        "page": 1,
    }
    bills = []
    while True:
        r = requests.get(url, headers=headers, params=params, timeout=30)
        if r.status_code != 200:
            break
        data = r.json()
        results = data.get("results", [])
        bills.extend(results)
        if not data.get("pagination", {}).get("next_url"):
            break
        params["page"] += 1
        time.sleep(0.2)
    print(f"Open States: {len(bills)} bills for {year}")
    return bills


def normalize_legiscan(raw: dict) -> dict:
    texts = enrich_texts(raw.get("texts", []))
    amendments = enrich_texts(raw.get("amendments", []))
    # Prefer state_link; fall back to constructing a CGA-style link if possible
    state_link = raw.get("state_link") or raw.get("url")
    return {
        "id": raw.get("bill_id"),
        "number": raw.get("bill_number") or raw.get("number"),
        "title": raw.get("title"),
        "description": raw.get("description"),
        "status": raw.get("status"),
        "status_date": raw.get("status_date"),
        "chamber": raw.get("chamber"),
        "introduced": raw.get("introduced"),
        "sponsors": raw.get("sponsors", []),
        "history": raw.get("history", []),
        "votes": raw.get("votes", []),
        "amendments": amendments,
        "texts": texts,
        "url": raw.get("url"),
        "state_link": state_link,
        "change_hash": raw.get("change_hash"),
        "source": "legiscan",
        "ai_summary": raw.get("ai_summary"),
    }


def normalize_openstates(raw: dict) -> dict:
    sponsors = []
    for s in raw.get("sponsorships", []):
        person = s.get("person", {}) or {}
        sponsors.append({"name": person.get("name"), "role": s.get("classification")})
    return {
        "id": raw.get("id"),
        "number": raw.get("identifier"),
        "title": raw.get("title"),
        "description": raw.get("abstracts", [{}])[0].get("abstract") if raw.get("abstracts") else None,
        "status": raw.get("latest_action_description"),
        "status_date": raw.get("latest_action_date"),
        "chamber": raw.get("from_organization", {}).get("classification") if raw.get("from_organization") else None,
        "introduced": raw.get("first_action_date"),
        "sponsors": sponsors,
        "history": raw.get("actions", []),
        "votes": raw.get("votes", []),
        "amendments": [],
        "texts": raw.get("versions", []),
        "url": None,
        "state_link": raw.get("sources", [{}])[0].get("url") if raw.get("sources") else None,
        "change_hash": raw.get("updated_at"),
        "source": "openstates",
        "ai_summary": None,
    }


def update_year(year: int):
    print(f"\n=== Updating {year} ===")
    data = load_json(year)
    existing = {str(b.get("id")): b for b in data.get("bills", []) if b.get("id")}

    raw_bills = fetch_legiscan_session(year)
    source = "legiscan"
    if not raw_bills:
        raw_bills = fetch_openstates_session(year)
        source = "openstates"

    updated_count = 0
    for raw in raw_bills:
        if source == "legiscan":
            bill_id = raw.get("bill_id")
            change_hash = raw.get("change_hash")
            existing_bill = existing.get(str(bill_id))
            if existing_bill and existing_bill.get("change_hash") == change_hash:
                continue
            detail = fetch_legiscan_bill(bill_id)
            if not detail:
                continue
            normalized = normalize_legiscan(detail)
        else:
            bill_id = raw.get("id")
            change_hash = raw.get("updated_at")
            existing_bill = existing.get(str(bill_id))
            if existing_bill and existing_bill.get("change_hash") == change_hash:
                continue
            normalized = normalize_openstates(raw)

        if existing_bill and existing_bill.get("ai_summary"):
            normalized["ai_summary"] = existing_bill["ai_summary"]

        existing[str(bill_id)] = normalized
        updated_count += 1
        time.sleep(0.25)

    data["bills"] = list(existing.values())
    if year >= 2027 and data["bills"]:
        data["status"] = "active"
    save_json(year, data)
    print(f"Updated {updated_count} bills for {year} (source: {source})")


def main():
    print("Connecticut Legislative Tracker Updater")
    for year in (2026, 2027):
        try:
            update_year(year)
        except Exception as e:
            print(f"Error updating {year}: {e}")


if __name__ == "__main__":
    main()
