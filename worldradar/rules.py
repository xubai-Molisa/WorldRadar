"""WR-05 baseline: reject unverifiable video records before deterministic selection."""
from collections import Counter
from datetime import date, datetime, timedelta
import unicodedata

from sources.blender import ENDPOINT as BLENDER_ENDPOINT, HOST as BLENDER_HOST, UUID

MAX_AGE_DAYS = 30
MAX_PER_PUBLISHER = 2
MAX_PER_CATEGORY = 2


def _key(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def _qualify(item, day):
    # Each source has an explicit metadata authority, not a user-supplied URL.
    if item["duration_evidence"] != BLENDER_ENDPOINT:
        return None
    prefix = "blender:"
    if not item["id"].startswith(prefix):
        return None
    uuid = item["id"][len(prefix):]
    if not UUID.fullmatch(uuid) or item["url"] != f"https://{BLENDER_HOST}/videos/watch/{uuid}":
        return None
    when = datetime.fromisoformat(item["published"])
    if when.utcoffset() != timedelta(0):
        return None
    if not (day - timedelta(days=MAX_AGE_DAYS) <= when.date() <= day):
        return None
    seconds = item["duration_seconds"]
    if type(seconds) is not int or not 1 <= seconds <= 2700:
        return None
    title_key = _key(item["title"])
    category_key = _key(item["category"])
    if not title_key or not category_key:
        return None
    return when, title_key, category_key


def order(candidates, day, budget=2700, limit=10):
    """Choose from authoritative records; do not publish or use network."""
    if not isinstance(day, date) or isinstance(day, datetime):
        raise TypeError("day must be a calendar date")
    if type(budget) is not int or not 0 <= budget <= 2700:
        raise ValueError("budget must be between 0 and 2700 seconds")
    if type(limit) is not int or not 0 <= limit <= 10:
        raise ValueError("limit must be between 0 and 10")
    qualified = []
    for item in candidates:
        try:
            signals = _qualify(item, day)
        except (KeyError, AttributeError, ValueError, TypeError, OverflowError):
            continue
        if signals:
            qualified.append((item, *signals))
    # Sort by recency, then shorter duration, then stable identity. Structural
    # tie-breaks ensure even contradictory duplicate records stay deterministic.
    qualified.sort(key=lambda row: (row[0]["duration_seconds"], row[0]["id"],
                                    row[1].isoformat(), row[0]["title"], row[0]["category"],
                                    _key(row[0]["event_id"]) if isinstance(row[0].get("event_id"), str) else ""))
    qualified.sort(key=lambda row: row[1], reverse=True)

    accepted, used = [], 0
    by_publisher, by_category = Counter(), Counter()
    ids, titles, events = set(), set(), set()
    for item, _, title, category in qualified:
        if len(accepted) >= limit:
            break
        event = item.get("event_id")
        event = _key(event) if isinstance(event, str) else ""
        seconds = item["duration_seconds"]
        publisher = BLENDER_HOST
        if (used + seconds > budget or item["id"] in ids or title in titles
                or (event and event in events) or by_publisher[publisher] >= MAX_PER_PUBLISHER
                or by_category[category] >= MAX_PER_CATEGORY):
            continue
        ids.add(item["id"])
        titles.add(title)
        if event:
            events.add(event)
        by_publisher[publisher] += 1
        by_category[category] += 1
        used += seconds
        accepted.append({
            "id": item["id"], "url": item["url"], "title": item["title"], "category": item["category"],
            "published": item["published"], "duration_seconds": seconds,
            "duration_evidence": BLENDER_ENDPOINT, "creator": "Blender 官方频道",
            "reason": "官方频道发布，时长已核对；在今日预算内。", **({"event_id": event} if event else {})
        })
    return accepted
