# Data and publishing contract

The repository README and live app.js remain authoritative for compatible fields. Inspect them before changing the schema. Current site uses the following shape:

```json
{
  "id": "2027-01-04",
  "label": "2027.01.04 — 2027.01.10",
  "start": "2027-01-04",
  "end": "2027-01-10",
  "notice": "本期覆盖及未核实情况",
  "coverage": {
    "summary": "本期核查概述",
    "notes": ["具体场馆及日期缺口"]
  },
  "events": [
    {
      "id": "seattle-music-example-act-venue",
      "city": "seattle",
      "category": "music",
      "title": "Example act",
      "titleZh": "示例艺人",
      "venue": "Example venue",
      "cityName": "Seattle",
      "start": "2027-01-04",
      "end": "2027-01-04",
      "description": "中文介绍（示例结构，不是实际节目）",
      "sourceUrl": "https://example.com/event",
      "sourceName": "主办方",
      "ticketUrl": "https://example.com/tickets",
      "type": "现场音乐",
      "tags": ["独立音乐"],
      "dates": [{"date": "2027-01-04", "times": ["19:30"]}],
      "song": {"title": "Example track", "url": "https://example.com/track"}
    }
  ]
}
```

- City enum: seattle, vancouver. Category enum: music, stage, commercial, arthouse.
- Dates use ISO local calendar days. Set `start/end` to the verified date or the overlap of the production span with the edition. An empty dates array means only a run range is known; explain it in `verification`. For a verified date without a time use empty times and disclose why. Never assign an unverified time.
- Optional fields: `image` (verified HTTPS), `imageAlt`, `price` (with currency), `type`, `tags`, `dates`, `song`, `verification`, `ticketLabel`.
- Use one stable unique ID per event/venue; merge repeat performances and multiple times into dates. For movies group same title where feasible; if grouped, use explicit venue/time strings or extend app.js compatibly and update venue filtering. Keep commercial and curated art screenings independently discoverable.
- `coverage.notes` must be specific and truthful. For new issues, add optional `coverage.matrix` with eight rows, each containing `city`, `category`, `checked` (list of actual venue/source names), `gaps` (list of unverified sources/dates), and `status` (complete, partial, blocked, or no-events-confirmed). Site still reads notes; summarize matrix findings there. Do not claim complete unless full coverage is evidenced.
- The index is `{"latest":"YYYY-MM-DD","issues":[{"id":"YYYY-MM-DD","label":"..."}]}`. Upsert the issue with stable ID, preserve historical labels, and sort by date descending. Use `?issue=YYYY-MM-DD` to link to a particular edition.
- Validator checks structure, uniqueness, date range, public URL shape and missing content; it cannot verify live event authenticity, source accessibility or coverage completeness. Perform those checks independently.
