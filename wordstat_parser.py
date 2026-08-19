#!/usr/bin/env python3
"""
Wordstat Parser v4 - Yandex Wordstat scraping via Chrome CDP.

Works in one browser tab, does not open new ones.
Collects: Popular (200 rows), Similar (200 rows), Dynamics (~24 months).

Requirements:
  - Chrome running with remote debugging: --remote-debugging-port=9222
  - pip install websockets
  - You must be logged into Yandex in that Chrome profile.

Usage:
  python wordstat_parser.py --kw "neural network" --save
  python wordstat_parser.py --kw "bitcoin,ethereum" --save
  python wordstat_parser.py --kw "какой-то запрос" --save --dir C:/my/output
  python wordstat_parser.py --kw "ключ" --cdp http://localhost:9222/json

Output: JSON files named ws_<keyword>.json in --dir (default ./data).
"""

import os, sys, json, time, re, asyncio, argparse
from datetime import datetime
from urllib.request import urlopen

DATA_DIR = os.path.join(os.getcwd(), "data")
CDP_HTTP = "http://localhost:9222/json"


# ── JS snippets ──────────────────────────────────────────────────────

# Focus input
JS_SEARCH = """(function() {
    var inp = document.querySelector('input[type="text"]');
    if (!inp) return "noinput";
    inp.focus();
    return "focus";
})()"""

# Dispatch Enter (SPA-compatible: keydown+keypress+keyup)
JS_ENTER = """(function() {
    var inp = document.querySelector('input[type="text"]');
    ["keydown","keypress","keyup"].forEach(function(t) {
        var evt = new KeyboardEvent(t, {
            key: "Enter", code: "Enter", keyCode: 13, which: 13,
            bubbles: true, cancelable: true
        });
        inp.dispatchEvent(evt);
    });
    return "enter";
})()"""

# Extract table (200 rows popular/similar)
JS_EXTRACT = """(function() {
    var rows = document.querySelectorAll("table tbody tr");
    var data = [];
    for (var i = 0; i < rows.length; i++) {
        var cells = rows[i].querySelectorAll("td, th");
        if (cells.length >= 2) {
            var q = (cells[0].innerText || "").trim();
            var c = (cells[1].innerText || "").trim();
            if (q && c) data.push({query: q, count: parseInt(c.replace(/\\s/g, "")) || 0});
        }
    }
    return JSON.stringify(data);
})()"""

# Extract dynamics (month + count)
JS_DYN = """(function() {
    var data = [];
    var tables = document.querySelectorAll("table");
    for (var t = 0; t < tables.length; t++) {
        var rows = tables[t].querySelectorAll("tbody tr");
        if (rows.length > 0 && rows.length <= 48) {
            for (var i = 0; i < rows.length; i++) {
                var cells = rows[i].querySelectorAll("td, th");
                if (cells.length >= 2) {
                    var lbl = (cells[0].innerText || "").trim();
                    var v = (cells[1].innerText || "").trim();
                    if (lbl && v) data.push({period: lbl, count: parseInt(v.replace(/\\s/g,"")) || 0});
                }
            }
        }
    }
    return JSON.stringify(data);
})()"""

# Click element by exact text (tabs/radio)
JS_CLICK = """(function() {
    var items = document.querySelectorAll("span, div, a, button, label");
    for (var i = 0; i < items.length; i++) {
        var el = items[i];
        if ((el.innerText || "").trim() === "__TEXT__" && el.offsetParent !== null) {
            el.click();
            return "ok";
        }
    }
    return "notfound";
})()"""


# ── CDP helpers ──────────────────────────────────────────────────────

def get_page_ws(cdp_http: str):
    """Get WebSocket URL of the first page tab."""
    with urlopen(cdp_http, timeout=10) as f:
        tabs = json.loads(f.read())
    for t in tabs:
        if t.get("type") == "page":
            return t.get("webSocketDebuggerUrl")
    raise RuntimeError("No page-type tabs found. Is Chrome running with --remote-debugging-port?")


async def cmd(ws, cid, method, params=None):
    msg = {"id": cid, "method": method, "params": params or {}}
    await ws.send(json.dumps(msg))
    while True:
        resp = json.loads(await ws.recv())
        if resp.get("id") == cid:
            return resp.get("result", {})


async def evaluate(ws, cid, js_expr):
    r = await cmd(ws, cid, "Runtime.evaluate", {
        "expression": js_expr, "returnByValue": True, "awaitPromise": False
    })
    return r.get("result", {}).get("value") if r else None


async def extract_json(ws, cid, js_code):
    raw = await evaluate(ws, cid, js_code)
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return []
    return []


async def wait_table(ws, cid, timeout=25):
    start = time.time()
    while time.time() - start < timeout:
        data = await extract_json(ws, cid, JS_EXTRACT)
        cid += 1
        if len(data) > 0:
            return True
        await asyncio.sleep(0.5)
    return False


# ── Main keyword loop ────────────────────────────────────────────────

async def process_keyword(ws, cid, keyword):
    result = {
        "keyword": keyword,
        "timestamp": datetime.now().isoformat(),
        "popular": [],
        "similar": [],
        "dynamics": []
    }

    print("  Navigate...")
    await cmd(ws, cid, "Page.navigate", {"url": "https://wordstat.yandex.ru"})
    cid += 1
    await asyncio.sleep(3)

    print("  Focus...")
    await evaluate(ws, cid, JS_SEARCH)
    cid += 1
    await asyncio.sleep(0.3)

    print(f"  Type: {keyword}")
    for ch in keyword:
        await cmd(ws, cid, "Input.insertText", {"text": ch})
        cid += 1
        await asyncio.sleep(0.03)

    await asyncio.sleep(0.3)
    await evaluate(ws, cid, JS_ENTER)
    cid += 1

    print("  Wait table...")
    ok = await wait_table(ws, cid)
    cid += 1
    if not ok:
        print(f"  No results for '{keyword}'")
        return None

    result["popular"] = await extract_json(ws, cid, JS_EXTRACT)
    print(f"  Popular: {len(result['popular'])} rows")

    click_js = JS_CLICK.replace("__TEXT__", "Похожие")
    await evaluate(ws, cid + 1, click_js)
    await asyncio.sleep(2)
    result["similar"] = await extract_json(ws, cid + 2, JS_EXTRACT)
    print(f"  Similar: {len(result['similar'])} rows")

    click_js = JS_CLICK.replace("__TEXT__", "Динамика")
    await evaluate(ws, cid + 3, click_js)
    await asyncio.sleep(2)
    result["dynamics"] = await extract_json(ws, cid + 4, JS_DYN)
    print(f"  Dynamics: {len(result['dynamics'])} months")

    return result


# ── CLI ─────────────────────────────────────────────────────────────

async def main():
    ap = argparse.ArgumentParser(description="Wordstat Parser v4")
    ap.add_argument("--kw", required=True, help="Keywords, comma-separated")
    ap.add_argument("--save", action="store_true", help="Save JSON to --dir")
    ap.add_argument("--dir", default=DATA_DIR, help="Output folder (default ./data)")
    ap.add_argument("--cdp", default=CDP_HTTP, help=f"CDP endpoint (default {CDP_HTTP})")
    args = ap.parse_args()

    kws = [k.strip() for k in args.kw.split(",") if k.strip()]
    save_dir = args.dir
    os.makedirs(save_dir, exist_ok=True)

    print(f"Wordstat Parser v4 - {len(kws)} keywords")
    print(f"Keywords: {', '.join(kws)}")
    print(f"Output: {save_dir}")

    try:
        page_ws = get_page_ws(args.cdp)
        print("CDP connected")
    except Exception as e:
        print(f"CDP error: {e}")
        print("Start Chrome with: chrome.exe --remote-debugging-port=9222 --user-data-dir=<profile>")
        sys.exit(1)

    import websockets
    async with websockets.connect(page_ws) as ws:
        cid = 1
        for kw in kws:
            print(f"\n--- {kw} ---")
            data = await process_keyword(ws, cid, kw)
            cid += 50
            if data and args.save:
                safe_name = re.sub(r'[\\/*?:"<>|]', "_", kw)[:40]
                fpath = os.path.join(save_dir, f"ws_{safe_name}.json")
                with open(fpath, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                print(f"  Saved: {fpath}")

    print("\nDone.")


if __name__ == "__main__":
    asyncio.run(main())