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

TICKET_LINKS = {"official-event", "authorized-event", "official-venue", "authorized-venue"}
TICKET_STATUSES = TICKET_LINKS | {"unverified", "not-required", "venue-selection"}
DISCOVERY_DOMAINS = {"kinocalendar.com", "bigscreen.com", "cinemaclock.com", "tribute.ca", "tributemovies.com", "frontrowcentre.com", "jambase.com", "songkick.com", "bandsintown.com", "seattle-noiz.com", "quockerwodger.ca", "rhythmchanges.ca", "cinematlas.net", "vancouverplays.com", "vpl.ca", "seattleindie.club", "howdidimissthat.com", "seattlemag.com", "artisthere.ca", "mirucity.com", "explore-sammamish.org"}
def nonempty(value):
    return isinstance(value, str) and bool(value.strip())

def discovery_url(value):
    if not valid_url(value):
        return False
    hostname = urlsplit(value).hostname.lower()
    return any(hostname == d or hostname.endswith("." + d) for d in DISCOVERY_DOMAINS)

def check_ticket(item, prefix, grouped, strict, errors, warnings, stats):
    status = item.get("ticketStatus")
    url = item.get("ticketUrl")
    if not status and not strict:
        stats["legacy"] += 1
        if url and discovery_url(url):
            warnings.append(prefix + ": legacy ticketUrl points to discovery site")
        return
    if status not in TICKET_STATUSES:
        errors.append(prefix + ": missing/invalid ticketStatus")
        return
    if grouped:
        if status != "venue-selection" or url:
            errors.append(prefix + ": grouped movie must have venue-selection and no top-level ticketUrl")
        return
    if status == "venue-selection":
        errors.append(prefix + ": venue-selection requires venue rows")
        return
    stats[status] += 1
    if status in TICKET_LINKS:
        if not valid_url(url, True) or discovery_url(url):
            errors.append(prefix + ": verified ticketUrl must be HTTPS, not a discovery/blog URL")
        if not valid_url(item.get("ticketEvidence"), True) or not date(item.get("ticketCheckedAt")):
            errors.append(prefix + ": verified ticket link requires ticketEvidence and ticketCheckedAt")
    elif url:
        errors.append(prefix + ": unavailable/unverified ticket must omit ticketUrl")
    elif not nonempty(item.get("ticketNote")):
        errors.append(prefix + ": unavailable/unverified ticket requires ticketNote")
    if item.get("referenceUrl") and not valid_url(item["referenceUrl"]):
        errors.append(prefix + ": invalid referenceUrl")

def validate(issue, strict=False):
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
    ticket_stats = collections.Counter()
    image_stats = collections.Counter()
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
        if not valid_url(e.get("sourceUrl")):
            errors.append(f"{p}: invalid sourceUrl")
        venues = e.get("venues", [])
        if not isinstance(venues, list):
            errors.append(f"{p}: venues must be a list")
            venues = []
        check_ticket(e, p, bool(venues), strict, errors, warnings, ticket_stats)
        venue_names = set()
        for vi, v in enumerate(venues):
            vp = f"{p}.venues[{vi}]"
            if not isinstance(v, dict):
                errors.append(vp + ": venue must be an object")
                continue
            for field in ("name", "cityName"):
                if not nonempty(v.get(field)):
                    errors.append(f"{vp}: missing {field}")
            if v.get("name") in venue_names:
                errors.append(vp + ": duplicate venue")
            venue_names.add(v.get("name"))
            if not valid_url(v.get("sourceUrl")):
                errors.append(vp + ": invalid sourceUrl")
            check_ticket(v, vp, False, strict, errors, warnings, ticket_stats)
            vd = v.get("dates")
            if not isinstance(vd, list) or not vd:
                errors.append(vp + ": list actual dates, not generic schedule")
                continue
            vseen = set()
            for di, d in enumerate(vd):
                dp = f"{vp}.dates[{di}]"
                if not isinstance(d, dict):
                    errors.append(dp + ": invalid date entry")
                    continue
                day = date(d.get("date"))
                if not day or (s and t and not s <= day <= t) or day in vseen:
                    errors.append(dp + ": invalid or duplicate screening date")
                vseen.add(day)
                times = d.get("times")
                if not isinstance(times, list) or any(not nonempty(x) for x in times):
                    errors.append(dp + ": invalid times")
                if d.get("ticketUrl") or d.get("ticketStatus"):
                    check_ticket(d, dp, False, strict, errors, warnings, ticket_stats)
        image_status = e.get("imageStatus")
        if image_status is None and not strict:
            image_status = "legacy" if e.get("image") else "missing"
        if image_status not in ("verified", "missing", "legacy") or (strict and image_status == "legacy"):
            errors.append(f"{p}: missing/invalid imageStatus; legacy not allowed in strict mode")
        else:
            image_stats[image_status] += 1
        if e.get("image"):
            if not valid_url(e["image"], True):
                errors.append(f"{p}: image must use HTTPS")
            else:
                photo_count += 1
        if image_status == "verified":
            if not valid_url(e.get("image"), True) or not valid_url(e.get("imageSourceUrl"), True) or not nonempty(e.get("imageAlt")):
                errors.append(f"{p}: verified image requires image, imageSourceUrl and imageAlt")
        if image_status == "missing" and (e.get("image") or ((strict or e.get("imageStatus")) and not nonempty(e.get("imageNote")))):
            errors.append(f"{p}: missing image must omit image and explain imageNote")
        if image_status == "missing":
            warnings.append(f"{p} {e.get('title')}: missing image")
        if e.get("ticketStatus") == "unverified":
            warnings.append(f"{p} {e.get('title')}: unverified ticket")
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
            if d.get("ticketUrl") or d.get("ticketStatus"):
                check_ticket(d, f"{p}.dates[{d.get('date')}]", False, strict, errors, warnings, ticket_stats)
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
    stats = {"cards": len(events), "counts": {f"{r}/{c}": counts[r,c] for r,c in sorted(LANES)}, "unique_film_titles": {r: len(films[r]) for r in REGIONS}, "image_urls": photo_count, "image_status": dict(image_stats), "ticket_status": dict(ticket_stats), "specific_song_links": song_count}
    return errors, warnings, stats

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("issue")
    parser.add_argument("--strict", action="store_true", help="Require new issue ticket and image provenance fields")
    args = parser.parse_args()
    try:
        with open(args.issue, encoding="utf-8") as f:
            issue = json.load(f)
        errors, warnings, stats = validate(issue, strict=args.strict)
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
