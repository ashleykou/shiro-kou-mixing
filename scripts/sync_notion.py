#!/usr/bin/env python3
"""
Official Notion API v1 Sync Script for 康小白 Shiro Kou Mixing Engineer Website.

How to use for ongoing Notion maintenance:
1. Go to https://www.notion.so/my-integrations and create a new Internal Integration.
2. Copy the "Internal Integration Secret" (starts with ntn_ or secret_).
3. In Notion, open your Entrance, Credit, Mix with me, Online Mastering, and Gear Notes pages,
   click "..." (top right) -> "Connections" -> add your Integration.
4. Put NOTION_API_KEY=<your-secret> in .env.local (or export it in terminal / GitHub Secrets).
5. Run: python3 scripts/sync_notion.py

This script pulls all 5 pages directly from the official Notion REST API,
re-parses your exact existing layout (no Notion Database migration needed!),
downloads any new album covers locally so they never expire, and enriches
any newly added songs with 30s iTunes previews and YouTube MVs.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import parse_raw_notion as parser  # noqa: E402
import download_and_enrich as enricher  # noqa: E402
import expand_full_albums as album_expander  # noqa: E402

NOTION_VERSION = "2022-06-28"
PAGE_IDS = {
    "entrance": "0f3dcee3f0494256baabe90fa39815e7",
    "credit": "1c1ffd9b41fd4107aae2e7715b81dddc",
    "mixing": "a3987dc6b20f4400a57c10f1dc2886b5",
    "mastering": "1271afb68cbf80a7b8c6ce8ea237f8f4",
    "gear": "51aeaa8ea0e14ff481816ec20eb6feb5",
}


def load_env_local():
    env_path = ROOT / ".env.local"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def notion_get(path: str, token: str) -> dict:
    url = f"https://api.notion.com/v1{path}"
    for attempt in range(6):
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Notion-Version": NOTION_VERSION,
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                retry_after = float(exc.headers.get("Retry-After", 1.5 * (attempt + 1)))
                time.sleep(max(retry_after, 1.0))
                continue
            if exc.code >= 500 and attempt < 5:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
        except Exception:
            if attempt < 5:
                time.sleep(1.2 * (attempt + 1))
                continue
            raise
    raise RuntimeError(f"Notion API request failed after retries: {path}")


def fetch_block_children(block_id: str, token: str) -> list[dict]:
    results = []
    cursor = None
    while True:
        qs = f"?page_size=100" + (f"&start_cursor={cursor}" if cursor else "")
        data = notion_get(f"/blocks/{block_id}/children{qs}", token)
        results.extend(data.get("results", []))
        if not data.get("has_more"):
            break
        cursor = data.get("next_cursor")
    return results


def convert_rich_text(rt_list: list[dict]) -> tuple[str, list[dict]]:
    full = []
    segs = []
    for rt in rt_list or []:
        txt = rt.get("plain_text", "")
        full.append(txt)
        ann = rt.get("annotations") or {}
        color = ann.get("color")
        color_css = None
        if color and color != "default":
            if "red" in color:
                color_css = "var(--c-redTexSec)"
            elif "blue" in color:
                color_css = "var(--c-bluTexSec)"
            elif "gray" in color:
                color_css = "var(--c-texSec)"
        segs.append(
            {
                "text": txt,
                "href": rt.get("href"),
                "bold": bool(ann.get("bold")),
                "italic": bool(ann.get("italic")),
                "code": bool(ann.get("code")),
                "color": color_css,
            }
        )
    return "".join(full), segs


def convert_notion_block(b: dict, token: str) -> dict:
    btype = b.get("type", "unknown")
    bid = b.get("id", "")
    payload = b.get(btype) or {}

    type_map = {
        "heading_1": "header",
        "heading_2": "sub_header",
        "heading_3": "sub_sub_header",
        "paragraph": "text",
        "bulleted_list_item": "bulleted_list",
        "numbered_list_item": "numbered_list",
        "column_list": "column_list",
        "column": "column",
        "image": "image",
        "video": "video",
        "embed": "video",
        "bookmark": "bookmark",
        "callout": "callout",
        "toggle": "toggle",
        "divider": "divider",
        "quote": "quote",
        "table": "table",
        "table_row": "table_row",
        "child_page": "page",
        "link_to_page": "alias",
    }
    norm_type = type_map.get(btype, btype)
    out: dict = {"id": bid, "type": norm_type, "text": "", "segments": []}

    if "rich_text" in payload:
        txt, segs = convert_rich_text(payload["rich_text"])
        out["text"] = txt
        out["segments"] = segs

    if btype == "image":
        src = ""
        if payload.get("type") == "file":
            src = (payload.get("file") or {}).get("url", "")
        elif payload.get("type") == "external":
            src = (payload.get("external") or {}).get("url", "")
        cap_txt, _ = convert_rich_text(payload.get("caption", []))
        out["image"] = {"src": src, "caption": cap_txt, "linkHref": None}
    elif btype in ("video", "embed"):
        src = ""
        if payload.get("type") == "external":
            src = (payload.get("external") or {}).get("url", "")
        elif payload.get("type") == "file":
            src = (payload.get("file") or {}).get("url", "")
        elif payload.get("url"):
            src = payload["url"]
        yt_id = parser.extract_youtube_id(src)
        if yt_id:
            src = f"https://www.youtube.com/embed/{yt_id}"
        cap_txt, _ = convert_rich_text(payload.get("caption", []))
        out["video"] = {"src": src, "caption": cap_txt}
    elif btype == "bookmark":
        url = payload.get("url", "")
        cap_txt, _ = convert_rich_text(payload.get("caption", []))
        out["bookmark"] = {"href": url, "title": cap_txt or url, "description": ""}
        out["text"] = cap_txt or url
    elif btype == "child_page":
        title = payload.get("title", "")
        pid = bid.replace("-", "")
        href = f"https://sonysony.notion.site/{pid}"
        out["text"] = title
        out["href"] = href
        out["segments"] = [{"text": title, "href": href, "bold": False, "italic": False, "code": False, "color": None}]
    elif btype == "table_row":
        cells = []
        cell_texts = []
        for cell_rt in payload.get("cells", []):
            ct, cs = convert_rich_text(cell_rt)
            cells.append({"text": ct, "segments": cs})
            cell_texts.append(ct)
        out["cells"] = cells
        out["text"] = " | ".join(cell_texts)

    if b.get("has_children") and btype not in ("child_page", "child_database"):
        children = fetch_block_children(bid, token)
        out["children"] = [convert_notion_block(c, token) for c in children]

    return out


def fetch_page(key: str, page_id: str, token: str) -> dict:
    print(f"Fetching Notion page [{key}] ({page_id})...")
    meta = notion_get(f"/pages/{page_id}", token)
    title = ""
    props = meta.get("properties") or {}
    for prop in props.values():
        if prop.get("type") == "title":
            title, _ = convert_rich_text(prop.get("title", []))
            break
    cover = None
    cov = meta.get("cover") or {}
    if cov.get("type") == "file":
        cover = (cov.get("file") or {}).get("url")
    elif cov.get("type") == "external":
        cover = (cov.get("external") or {}).get("url")
    icon = None
    ic = meta.get("icon") or {}
    if ic.get("type") == "emoji":
        icon = ic.get("emoji")

    raw_children = fetch_block_children(page_id, token)
    blocks = [convert_notion_block(c, token) for c in raw_children]
    return {
        "key": key,
        "pageId": page_id,
        "url": meta.get("url", f"https://sonysony.notion.site/{page_id}"),
        "title": title,
        "icon": icon,
        "coverImage": cover,
        "blocks": blocks,
    }


def main():
    load_env_local()
    token = os.environ.get("NOTION_API_KEY", "").strip()
    if not token:
        print("ERROR: NOTION_API_KEY is not set.")
        print("Set NOTION_API_KEY in .env.local or your environment, then re-run:")
        print("  python3 scripts/sync_notion.py")
        sys.exit(1)

    pages = {}
    for key, pid in PAGE_IDS.items():
        pages[key] = fetch_page(key, pid, token)

    # Save API snapshot in the same shape as raw extraction so parser runs identically
    raw_dir = ROOT / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "step_79.json").write_text(
        json.dumps(
            {
                "value": {
                    "exportedAt": datetime.now(timezone.utc).isoformat(),
                    "pages": {k: pages[k] for k in ("entrance", "mixing", "mastering", "gear")},
                }
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (raw_dir / "step_46.json").write_text(
        json.dumps(
            {
                "value": {
                    "exportedAt": datetime.now(timezone.utc).isoformat(),
                    "credit": pages["credit"],
                }
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("Parsing synced Notion blocks...")
    parser.main()
    print("Downloading new covers and enriching tracks...")
    enricher.main()
    print("Expanding full-album releases with complete tracklists...")
    album_expander.main()
    print("Notion sync complete! public/data/site-data.json is up to date.")


if __name__ == "__main__":
    main()
