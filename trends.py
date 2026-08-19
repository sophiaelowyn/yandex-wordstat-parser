#!/usr/bin/env python3
"""
Trends Explorer - Google Trends + quick trending analytics.

Finds trends by niche: interest over time, top related queries, rising queries, regions.

Usage:
  python trends.py --nice "ai" --days 30
  python trends.py --kw "neural network,chatgpt" --days 7 --all
  python trends.py --list                     # show default niches
  python trends.py --nice "crypto" --top      # only top related queries
  python trends.py --nice "ai" --days 1       # yesterday only
  python trends.py --kw "bitcoin" --json      # machine-readable output

Requires: pip install pytrends
Note: Google rate-limits (429). Script pauses ~3s between requests and retries 3x.
"""

import os, sys, time, json, argparse

# ─── Google Trends ───────────────────────────────────────────────────
HAS_PYTRENDS = False
try:
    from pytrends.request import TrendReq
    HAS_PYTRENDS = True
except ImportError:
    pass

# ─── Default niches (examples - replace with your own) ───────────────
DEFAULT_NICHES = {
    "ai":       ["artificial intelligence", "chatgpt", "midjourney", "neural network"],
    "crypto":   ["bitcoin", "cryptocurrency", "ethereum", "ton", "defi"],
    "anime":    ["anime", "manga", "cosplay"],
    "movies":   ["movie", "series", "marvel", "cinema"],
    "sports":   ["sport", "football", "hockey", "ufc"],
    "games":    ["games", "gaming", "steam", "playstation", "xbox"],
}

# Default region / locale - override with --geo and --hl
DEFAULT_GEO = "RU"
DEFAULT_HL = "ru-RU"


# ─── Google Trends Client with retry ─────────────────────────────────
class GTrends:
    def __init__(self, geo: str = DEFAULT_GEO, hl: str = DEFAULT_HL):
        if not HAS_PYTRENDS:
            raise ImportError("pytrends not installed. Run: pip install pytrends")
        self._client = None
        self._last_req = 0
        self._geo = geo
        self._hl = hl

    def _get_client(self):
        if self._client is None:
            self._client = TrendReq(
                hl=self._hl, tz=180, timeout=(5, 15),
                requests_args={'headers': {'User-Agent': 'Mozilla/5.0'}}
            )
        return self._client

    def _rate_limit(self):
        """Pause between requests - no more than once per 3 sec."""
        now = time.time()
        since = now - self._last_req
        if since < 3.0:
            time.sleep(3.0 - since)
        self._last_req = time.time()

    def fetch(self, keywords, timeframe='today 3-m'):
        """Interest over time for keyword list."""
        self._rate_limit()
        pt = self._get_client()
        for attempt in range(3):
            try:
                pt.build_payload(keywords, cat=0, timeframe=timeframe, geo=self._geo, gprop='')
                io = pt.interest_over_time()
                if not io.empty:
                    io = io.drop(columns=['isPartial'])
                return io
            except Exception as e:
                if '429' in str(e) and attempt < 2:
                    wait = 5 * (attempt + 1)
                    print(f"  429, waiting {wait}s...")
                    time.sleep(wait)
                    self._client = None
                    continue
                raise

    def regions(self, keywords):
        """Regional popularity."""
        self._rate_limit()
        pt = self._get_client()
        for attempt in range(3):
            try:
                pt.build_payload(keywords, timeframe='today 3-m', geo=self._geo)
                return pt.interest_by_region(resolution='COUNTRY', inc_low_vol=True)
            except Exception as e:
                if '429' in str(e) and attempt < 2:
                    time.sleep(5 * (attempt + 1))
                    self._client = None
                    continue
                raise

    def related(self, keyword):
        """Related queries (top + rising)."""
        self._rate_limit()
        pt = self._get_client()
        for attempt in range(3):
            try:
                pt.build_payload([keyword], timeframe='today 3-m', geo=self._geo)
                rq = pt.related_queries()
                data = rq.get(keyword, {})
                return {'top': data.get('top'), 'rising': data.get('rising')}
            except Exception as e:
                if '429' in str(e) and attempt < 2:
                    time.sleep(5 * (attempt + 1))
                    self._client = None
                    continue
                raise


# ─── Formatters ──────────────────────────────────────────────────────
def fmt_interest(io, label="Interest over time"):
    if io is None or io.empty:
        return f"  {label}: no data"
    lines = [f"  {label}:"]
    tail = io.tail(min(14, len(io)))
    for idx, row in tail.iterrows():
        date_str = idx.strftime("%d.%m")
        vals = "  ".join(f"{v:>4}" for _, v in row.items())
        lines.append(f"    {date_str}  {vals}")
    return "\n".join(lines)


def fmt_regions(reg, kw, top_n=8):
    if reg is None or reg.empty or kw not in reg.columns:
        return "  Regions: no data"
    lines = [f"  Top regions ({kw}):"]
    top = reg.sort_values(kw, ascending=False).head(top_n)
    for idx, row in top.iterrows():
        lines.append(f"    {idx:<25s} {row[kw]:>3}")
    return "\n".join(lines)


def fmt_related(rel, label=""):
    parts = []
    top = rel.get('top')
    if top is not None and not top.empty:
        parts.append(f"  Top queries{label}:")
        for _, row in top.head(10).iterrows():
            q = row.get('query', '')
            v = row.get('value', 0)
            parts.append(f"    {q:<35s} {v:>3}")
    rising = rel.get('rising')
    if rising is not None and not rising.empty:
        parts.append(f"  Rising{label}:")
        for _, row in rising.head(10).iterrows():
            q = row.get('query', '')
            parts.append(f"    {q:<35s} UP")
    return "\n".join(parts) if parts else "  Related: no data"


# ─── Timeframe helpers ────────────────────────────────────────────────
def parse_days(days: int) -> str:
    if days <= 1:
        return 'now 1-d'
    elif days <= 7:
        return 'now 7-d'
    elif days <= 30:
        return 'today 1-m'
    elif days <= 90:
        return 'today 3-m'
    elif days <= 365:
        return 'today 12-m'
    else:
        return 'today 5-y'


# ─── CLI ───────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Trends Explorer - find trends by niche")
    parser.add_argument("--niche", help="Niche name (see --list) or arbitrary keyword")
    parser.add_argument("--niches", help="Multiple niches, comma-separated")
    parser.add_argument("--kw", help="Custom keywords, comma-separated (instead of niche)")
    parser.add_argument("--days", type=int, default=30, help="Depth: 1, 3, 7, 30, 90, 365")
    parser.add_argument("--top", action="store_true", help="Only top queries")
    parser.add_argument("--regions", action="store_true", help="Show regions")
    parser.add_argument("--list", action="store_true", help="List default niches")
    parser.add_argument("--json", action="store_true", help="JSON output")
    parser.add_argument("--all", action="store_true", help="All analytics at once")
    parser.add_argument("--geo", default=DEFAULT_GEO, help=f"Region (default: {DEFAULT_GEO})")
    parser.add_argument("--hl", default=DEFAULT_HL, help=f"Locale (default: {DEFAULT_HL})")
    args = parser.parse_args()

    if args.list:
        print("Available niches:")
        for name, kws in DEFAULT_NICHES.items():
            print(f"  {name:<12s} {', '.join(kws)}")
        return

    keywords = []
    if args.kw:
        keywords = [k.strip() for k in args.kw.split(",")]
    elif args.niche:
        if args.niche in DEFAULT_NICHES:
            keywords = DEFAULT_NICHES[args.niche]
        else:
            keywords = [args.niche]
    elif args.niches:
        for n in args.niches.split(","):
            n = n.strip()
            if n in DEFAULT_NICHES:
                keywords.extend(DEFAULT_NICHES[n])
            else:
                keywords.append(n)
    else:
        parser.print_help()
        return

    keywords = list(dict.fromkeys(k.lower() for k in keywords if k))
    tf = parse_days(args.days)

    if not HAS_PYTRENDS:
        print("pytrends is not installed. Install: pip install pytrends")
        sys.exit(1)

    gt = GTrends(geo=args.geo, hl=args.hl)
    mode = "top" if args.top else "all"
    results = {}

    if mode == "all":
        print(f"\n{'='*60}")
        print(f"  Google Trends: {', '.join(keywords)}")
        print(f"  Period: {args.days} days ({tf}) | Region: {args.geo}")
        print(f"{'='*60}")
        try:
            io = gt.fetch(keywords, timeframe=tf)
            print(f"\n{fmt_interest(io)}")
            if args.json and io is not None:
                results['interest'] = io.to_dict()
        except Exception as e:
            print(f"  Error interest: {e}")

    if mode in ("all", "top"):
        for kw in keywords[:3]:  # max 3 keywords for related
            try:
                rel = gt.related(kw)
                label = f' for "{kw}"'
                print(f"\n{fmt_related(rel, label)}")
                if args.json:
                    results[f'related_{kw}'] = {
                        k: (v.to_dict() if v is not None else None)
                        for k, v in rel.items()
                    }
            except Exception as e:
                print(f"  Error related ({kw}): {e}")
            time.sleep(2)

    if args.regions or args.all:
        try:
            reg = gt.regions(keywords)
            for kw in keywords:
                print(f"\n{fmt_regions(reg, kw)}")
                if args.json:
                    results[f'regions_{kw}'] = reg.to_dict()
        except Exception as e:
            print(f"  Error regions: {e}")

    if args.json:
        print(f"\n--- JSON ---\n{json.dumps(results, ensure_ascii=False, default=str)}")


if __name__ == "__main__":
    main()