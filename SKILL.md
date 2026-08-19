---
name: workstats
description: "Keyword research pipeline: Google Trends + Yandex Wordstat → filter → top keywords for content SEO. Used for TG channels, Dzen articles, and landing pages."
version: 1.0.0
author: G Tech Media
license: MIT
platforms: [windows, macos, linux]
metadata:
  hermes:
    tags: [keyword, research, seo, wordstat, trends, content-planning]
    related_skills: [seo-content, seo-tg-post, content-strategy]
---

# Workstats - Keyword Research Pipeline

## Purpose

Collect and analyze search queries by niche for SEO content optimization.
Pipeline: Google Trends (quick overview) → Yandex Wordstat (exact volumes) → filtering → top keywords.

## Tools

### 1. Google Trends (`trends.py`)

Quick trend overview: interest by day, related queries, rising queries, regions.

```bash
# Custom keywords
python trends.py --kw "ai,chatgpt" --days 30
python trends.py --kw "bitcoin,ethereum" --days 7 --all

# All analytics at once (interest + top + rising + regions)
python trends.py --kw "neural network" --all

# Machine output
python trends.py --kw "ai" --json

# Region/locale override
python trends.py --kw "ai" --geo RU --hl ru-RU
```

**Install:** `pip install pytrends`

**Limitations:** Google 429s on frequent requests. Script pauses ~3s between calls and retries 3x.

### 2. Yandex Wordstat (`wordstat_parser.py`)

Exact search volumes from Yandex. Works through Chrome CDP (browser on port 9222, logged into Yandex).

```bash
# One keyword
python wordstat_parser.py --kw "нейросеть" --save

# Multiple keywords (sequentially, one tab)
python wordstat_parser.py --kw "нейросеть,биткоин" --save --dir ./data
```

**Collects:** Popular (200 rows), Similar (200 rows), Dynamics (24 months).
**Saves:** JSON to `./data/ws_<keyword>.json`.

### 3. Filtering and Analysis

After raw collection (JSON in `data/`):

1. Remove junk: ecosystem/competitor terms (alisa, gigachat, sber, etc.)
2. Split by frequency:

| Category | Threshold | Description |
|-----------|-----------|-------------|
| High (HF) | >100K | Broad queries, high traffic, high competition |
| Mid (MF)  | 10K-100K | Sweet spot, targeted traffic |
| Low (LF)  | 500-10K | Long tail, low competition, high conversion |

3. Dynamics: keep keys with growing/stable dynamics
4. Result: top 10-20 keywords for SEO

## Technical Details - Wordstat Parser

### Critical: text input in SPA/React

Wordstat is a React SPA. Plain `input.value = 'text'` via JS does NOT trigger onChange.
Use `Input.insertText` via CDP:

```python
# Focus
await evaluate(ws, cid, "document.querySelector('input').focus()")

# Character-by-character via CDP (triggers React)
for ch in keyword:
    await cmd(ws, cid, "Input.insertText", {"text": ch})
    await asyncio.sleep(0.03)
```

### Enter key dispatch

SPA listens to several events. Send all three:

```javascript
["keydown", "keypress", "keyup"].forEach(function(type) {
    var evt = new KeyboardEvent(type, {
        key: "Enter", code: "Enter", keyCode: 13, which: 13,
        bubbles: true, cancelable: true
    });
    inp.dispatchEvent(evt);
});
```

### CDP connection

Use the direct page WebSocket, not browser-level:

```python
# Take page WS, not browser WS
with urlopen("http://localhost:9222/json") as f:
    tabs = json.loads(f.read())
for t in tabs:
    if t.get("type") == "page":
        ws_url = t.get("webSocketDebuggerUrl")
```

Browser-level WS + `Target.attachToTarget` is more complex and less reliable.

### Data format

```json
{
  "keyword": "нейросеть",
  "timestamp": "2026-06-05T17:51:37",
  "popular": [
    {"query": "нейросеть фото", "count": 591135}
  ],
  "similar": [
    {"query": "нейронные сети", "count": 67516}
  ],
  "dynamics": [
    {"period": "июнь 2024", "count": 3127025}
  ]
}
```

## Typical pipeline for a new niche

1. `trends.py --kw "<niche terms>" --days 90` - trend overview, rising queries
2. Pick 5-10 keywords from rising/top
3. `wordstat_parser.py --kw "kw1,kw2" --save` - exact Yandex volumes
4. Read JSON from `data/`, filter junk
5. Compose top 10-20 keywords for SEO articles

## GEO keywords (local business)

For beauty salons, shops and other local businesses - special filtering:

**Method `Service + Geo`** - keyword is valid ONLY if it contains BOTH service AND geography.

```python
service_words = ["стрижк","парикмахер","окрашиван","салон красот"]
geo_words = ["спб","санкт-петербург","петербург","москв"]

filtered = {}
for q, c in combined.items():
    if not any(w in q for w in service_words) or not any(w in q for w in geo_words):
        continue
    if any(stop in q for stop in ["плитка","ламинат","авто","интим"]):
        continue
    filtered[q] = c
```

Frequency thresholds for local business are lower than federal niches:
- HF: >5K (vs >100K federal)
- MF: 500-5000

## Requirements

```
pytrends
websockets
requests
```

Install: `pip install -r requirements.txt`

## Chrome CDP setup (for Wordstat)

```bash
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:/path/to/profile" --no-first-run --start-maximized
```

Login to Yandex (wordstat.yandex.ru) once in that profile.