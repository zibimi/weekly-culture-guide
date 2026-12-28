#!/usr/bin/env python3
"""Validate weekly guide JSON without network calls; report coverage warnings."""
import argparse
import collections
import datetime as dt
import json
import sys
from urllib.parse import urlsplit

REGIONS = ("seattle", "vancouver")
CATEGORIES = ("music", "stage", "commercial", "arthouse")
LANES = {(r, c) for r in REGIONS for c in CATEGORIES}

def date(value):
    try:
        d = dt.date.fromisoformat(value)
        return d if d.isoformat() == value else None
    except (TypeError, ValueError):
        return None

def valid_url(value, https_only=False):
    if not isinstance(value, str):
        return False
    try:
        parts = urlsplit(value)
        return parts.scheme in (("https",) if https_only else ("http", "https")) and bool(parts.hostname) and not parts.username and not parts.password
    except ValueError:
        return False

def validate(issue):
    errors, warnings = [], []
    if not isinstance(issue, dict):
        return ["root must be an object"], warnings, {}
    start, end = date(issue.get("start")), date(issue.get("end"))
    if not start or not end or start.weekday() != 0 or (end-start).days != 6 or issue.get("id") != issue.get("start"):
        errors.append("edition id/start must be Monday; end must be six days later")
    for f in ("label", "notice"):
        if not isinstance(issue.get(f), str) or not issue[f].strip():
            errors.append(f"missing {f}")
    coverage = issue.get("coverage")
    if not isinstance(coverage, dict) or not coverage.get("summary") or not coverage.get("notes"):
        errors.append("coverage.summary and specific coverage.notes are required")
        coverage = {}
    events = issue.get("events")
    if not isinstance(events, list):
        return errors + ["events must be a list"], warnings, {}
    counts, ids, films = collections.Counter(), set(), collections.defaultdict(set)
    photo_count = song_count = unknown_times = 0
    for i, e in enumerate(events):
        p = f"event[{i}]"
        if not isinstance(e, dict):
            errors.append(p + " must be an object")
            continue
        for f in ("id", "title", "titleZh", "venue", "cityName", "description", "sourceName"):
            if not isinstance(e.get(f), str) or not e[f].strip():
                errors.append(f"{p}: missing {f}")
        ident = e.get("id")
        if isinstance(ident, str):
            if ident in ids:
                errors.append(f"{p}: duplicate id {ident}")
            ids.add(ident)
        lane = (e.get("city"), e.get("category"))
        if lane not in LANES:
            errors.append(f"{p}: invalid city/category")
        else:
            counts[lane] += 1
            if lane[1] in ("commercial", "arthouse") and isinstance(e.get("title"), str):
                films[lane[0]].add(e["title"].strip().casefold())
        s, t = date(e.get("start")), date(e.get("end", e.get("start")))
        if not s or not t or s > t or (start and end and not (start <= s <= t <= end)):
            errors.append(f"{p}: invalid date range")
        for f in ("sourceUrl", "ticketUrl"):
            if not valid_url(e.get(f)):
                errors.append(f"{p}: invalid {f}")
        if e.get("image"):
            if not valid_url(e["image"], True):
                errors.append(f"{p}: image must use HTTPS")
            else:
                photo_count += 1
        song = e.get("song")
        if song:
            if not isinstance(song, dict) or not isinstance(song.get("title"), str) or not valid_url(song.get("url")):
                errors.append(f"{p}: invalid song")
            elif "未核实" not in song["title"] and "试听搜索" not in song["title"]:
                song_count += 1
        dates = e.get("dates", [])
        if not isinstance(dates, list):
            errors.append(f"{p}: dates must be a list")
            dates = []
        seen = set()
        if not dates:
            unknown_times += 1
        for d in dates:
            if not isinstance(d, dict):
                errors.append(f"{p}: invalid dates entry")
                continue
            day = date(d.get("date"))
            times = d.get("times")
            if not day or (s and t and not (s <= day <= t)) or day in seen:
                errors.append(f"{p}: invalid or duplicate screening date")
            seen.add(day)
            if not isinstance(times, list) or any(not isinstance(x, str) or not x.strip() for x in times):
                errors.append(f"{p}: invalid times")
            elif not times:
                unknown_times += 1
    matrix = coverage.get("matrix")
    if isinstance(matrix, list):
        represented = set()
        for row in matrix:
            if not isinstance(row, dict):
                errors.append("invalid coverage.matrix row")
                continue
            lane = (row.get("city"), row.get("category"))
            if lane not in LANES or lane in represented or row.get("status") not in ("complete", "partial", "blocked", "no-events-confirmed"):
                errors.append("invalid or duplicate coverage.matrix lane/status")
                continue
            represented.add(lane)
            if not isinstance(row.get("checked"), list) or not isinstance(row.get("gaps"), list):
                errors.append("coverage.matrix requires checked and gaps lists")
        if represented != LANES:
            errors.append("coverage.matrix must contain all eight lanes")
    else:
        warnings.append("coverage.matrix absent: verify eight lanes and specific gaps manually")
    for lane in sorted(LANES):
        if counts[lane] == 0:
            warnings.append(f"empty lane {lane}: verify no-events or disclose gap")
    if photo_count < len(events):
        warnings.append(f"{len(events)-photo_count} cards lack a verified image URL")
    if song_count < sum(counts[(r,"music")] for r in REGIONS):
        warnings.append("some music cards lack a specific representative song")
    if unknown_times:
        warnings.append(f"{unknown_times} date/range entries have no specific times; disclose")
    stats = {"cards": len(events), "counts": {f"{r}/{c}": counts[r,c] for r,c in sorted(LANES)}, "unique_film_titles": {r: len(films[r]) for r in REGIONS}, "image_urls": photo_count, "specific_song_links": song_count}
    return errors, warnings, stats

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("issue")
    args = parser.parse_args()
    try:
        with open(args.issue, encoding="utf-8") as f:
            issue = json.load(f)
        errors, warnings, stats = validate(issue)
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    for msg in warnings:
        print("WARNING:", msg)
    for msg in errors:
        print("ERROR:", msg, file=sys.stderr)
    return 1 if errors else 0

if __name__ == "__main__":
    raise SystemExit(main())
