#!/usr/bin/env python3
"""
Download all Notion images locally into public/assets/covers/ and enrich all tracks
with strictly verified iTunes 30-second audio previews and YouTube MV embeds.
Outputs final production data to public/data/site-data.json + audit report.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
from html.parser import HTMLParser
import json
import mimetypes
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARSED_PATH = ROOT / "data" / "parsed-notion.json"
CACHE_PATH = ROOT / "data" / "media-cache.json"
OVERRIDES_PATH = ROOT / "data" / "media-overrides.json"
OUT_DATA_PATH = ROOT / "public" / "data" / "site-data.json"
REPORT_PATH = ROOT / "data" / "enrichment-report.json"
ASSETS_DIR = ROOT / "public" / "assets" / "media"

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def http_get(url: str, timeout: int = 18, headers: dict | None = None) -> tuple[bytes, str]:
    req_headers = {"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        ctype = resp.headers.get("Content-Type", "")
        return resp.read(), ctype


def ext_from_ctype_or_url(ctype: str, url: str) -> str:
    ct = ctype.split(";")[0].strip().lower()
    mapping = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/gif": ".gif",
        "image/svg+xml": ".svg",
        "image/x-icon": ".ico",
        "image/vnd.microsoft.icon": ".ico",
    }
    if ct in mapping:
        return mapping[ct]
    low = url.lower().split("?", 1)[0]
    for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".ico"):
        if low.endswith(ext):
            return ".jpg" if ext == ".jpeg" else ext
    return ".jpg"


def is_valid_image_bytes(raw: bytes, ctype: str) -> bool:
    if not raw or len(raw) < 64:
        return False
    ct = (ctype or "").split(";")[0].strip().lower()
    if ct.startswith("text/html") or ct.startswith("application/json"):
        return False
    head = raw[:64].lstrip()
    if head.lower().startswith((b"<!doctype html", b"<html")):
        return False
    return True


def download_image(url: str, slug: str, min_bytes: int = 200) -> str | None:
    if not url:
        return None
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    # Check if already downloaded with any common image ext
    for ext in (".jpg", ".png", ".webp", ".gif", ".svg", ".ico"):
        existing = ASSETS_DIR / f"{slug}{ext}"
        if existing.exists() and existing.stat().st_size >= min_bytes:
            return f"/assets/media/{slug}{ext}"

    for attempt in range(3):
        try:
            raw, ctype = http_get(url, timeout=20)
            if len(raw) < min_bytes or not is_valid_image_bytes(raw, ctype):
                continue
            ext = ext_from_ctype_or_url(ctype, url)
            out_file = ASSETS_DIR / f"{slug}{ext}"
            out_file.write_bytes(raw)
            return f"/assets/media/{slug}{ext}"
        except Exception:
            time.sleep(0.6 * (attempt + 1))
    return None


class _OGParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta: dict[str, str] = {}
        self.icons: list[tuple[int, str]] = []
        self._in_title = False
        self.title_parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        ad = {k.lower(): (v or "").strip() for k, v in attrs if k}
        if t == "title":
            self._in_title = True
        elif t == "meta":
            key = (ad.get("property") or ad.get("name") or "").lower()
            val = ad.get("content") or ""
            if key and val and key not in self.meta:
                self.meta[key] = val
        elif t == "link":
            rel = (ad.get("rel") or "").lower()
            href = ad.get("href") or ""
            if href and "icon" in rel:
                prio = 3 if "apple-touch-icon" in rel else (2 if "icon" in rel else 1)
                self.icons.append((prio, href))

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title_parts.append(data)


def fetch_bookmark_og(url: str) -> dict:
    """Fetch Open Graph title, description, image, and favicon for a bookmark URL."""
    res = {"title": None, "description": None, "imageUrl": None, "faviconUrl": None}
    if not url or not url.startswith("http"):
        return res
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
            },
        )
        with urllib.request.urlopen(req, timeout=14) as resp:
            final_url = resp.geturl() or url
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "html" not in ctype and "xml" not in ctype:
                return res
            raw = resp.read(512 * 1024)
            html = raw.decode("utf-8", errors="replace")
    except Exception:
        return res

    p = _OGParser()
    try:
        p.feed(html)
    except Exception:
        pass

    title = (
        p.meta.get("og:title")
        or p.meta.get("twitter:title")
        or "".join(p.title_parts).strip()
        or None
    )
    desc = (
        p.meta.get("og:description")
        or p.meta.get("twitter:description")
        or p.meta.get("description")
        or None
    )
    img_raw = (
        p.meta.get("og:image:secure_url")
        or p.meta.get("og:image")
        or p.meta.get("twitter:image")
        or p.meta.get("twitter:image:src")
    )
    img_url = urllib.parse.urljoin(final_url, img_raw) if img_raw else None

    fav_url = None
    if p.icons:
        p.icons.sort(key=lambda x: x[0], reverse=True)
        fav_url = urllib.parse.urljoin(final_url, p.icons[0][1])
    else:
        fav_url = urllib.parse.urljoin(final_url, "/favicon.ico")

    res["title"] = title
    res["description"] = desc
    res["imageUrl"] = img_url
    res["faviconUrl"] = fav_url
    return res


def norm_str(s: str) -> str:
    """Normalize string for strict cross-matching."""
    s = (s or "").lower()
    # Strip parenthetical notes like (電影主題曲), (feat. xxx), （cover）
    s = re.sub(r"[（(][^）)]*[）)]", " ", s)
    s = re.sub(r"[《》【】\[\]「」『』\"'.,!?！？：:、/\\\-_+&·・~～]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def compact_str(s: str) -> str:
    return re.sub(r"\s+", "", norm_str(s))


def artist_tokens(artist: str) -> list[str]:
    # Split collaborations like "柏霖 PoLin x A-Lin", "陳謙文 x 江國賓 x 黃少祺"
    clean = re.sub(r"[（(][^）)]*[）)]", " ", artist or "")
    parts = re.split(r"\s*(?:[xX×&+/,]|feat\.?|ft\.?|aka)\s*", clean)
    tokens = []
    for p in parts:
        p = p.strip()
        if p:
            tokens.append(p)
            # Also split Chinese + English like "Ella 陳嘉樺" -> ["Ella", "陳嘉樺"]
            sub = re.findall(r"[a-zA-Z0-9.']+|[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]+", p)
            if len(sub) > 1:
                for x in sub:
                    if len(x) >= 2:
                        tokens.append(x)
    return list(dict.fromkeys(tokens))


def title_matches(query_title: str, cand_title: str) -> bool:
    qt = compact_str(query_title)
    ct = compact_str(cand_title)
    if not qt or not ct:
        return False
    if qt == ct:
        return True
    if len(qt) >= 2 and (qt in ct or ct in qt):
        # Avoid matching huge compilation or wrong remix unless close
        ratio = min(len(qt), len(ct)) / max(len(qt), len(ct))
        if ratio >= 0.45 or qt in ct:
            return True
    return False


def artist_matches(query_artist: str, cand_artist: str, cand_title: str = "") -> bool:
    ca = compact_str(cand_artist)
    ct = compact_str(cand_title)
    toks = artist_tokens(query_artist)
    for t in toks:
        nt = compact_str(t)
        if len(nt) >= 2 and (nt in ca or ca in nt or nt in ct):
            return True
    return False


def search_itunes_track(artist: str, title: str, album: str = "") -> dict | None:
    """Query Apple iTunes Search API with strict artist+title verification."""
    clean_title = re.sub(r"[（(][^）)]*[）)]", "", title or "").strip() or title
    clean_artist = re.sub(r"[（(][^）)]*[）)]", "", artist or "").strip() or artist
    # Pick primary artist token for cleaner query
    a_toks = artist_tokens(clean_artist)
    primary_a = a_toks[0] if a_toks else clean_artist

    queries = [
        (f"{primary_a} {clean_title}", "TW"),
        (f"{clean_title} {primary_a}", "HK"),
        (f"{clean_title}", "TW"),
    ]
    if album and compact_str(album) != compact_str(clean_title):
        queries.insert(1, (f"{primary_a} {album} {clean_title}", "TW"))

    for q, country in queries:
        try:
            url = (
                "https://itunes.apple.com/search?"
                + urllib.parse.urlencode(
                    {"term": q, "country": country, "media": "music", "entity": "song", "limit": 12}
                )
            )
            raw, _ = http_get(url, timeout=12)
            res = json.loads(raw.decode("utf-8", errors="ignore"))
            results = res.get("results", [])
            best = None
            best_score = -1
            for item in results:
                prev = item.get("previewUrl")
                if not prev:
                    continue
                t_name = item.get("trackName", "")
                a_name = item.get("artistName", "")
                c_name = item.get("collectionName", "")
                if not title_matches(clean_title, t_name):
                    continue
                a_ok = artist_matches(clean_artist, a_name, t_name)
                alb_ok = bool(album and compact_str(album) and compact_str(album) in compact_str(c_name))
                if not (a_ok or alb_ok):
                    continue
                # Score exactness (prefer non-karaoke, non-instrumental, exact title)
                low_t = t_name.lower()
                if any(bad in low_t for bad in ("karaoke", "卡拉", "伴奏", "instrumental", "k歌", "cover")):
                    if "cover" not in (title or "").lower() and "演奏" not in (album or ""):
                        continue
                score = 0
                if compact_str(t_name) == compact_str(clean_title):
                    score += 50
                if a_ok:
                    score += 30
                if alb_ok:
                    score += 20
                if "live" in low_t and "live" not in (title + album).lower():
                    score -= 15
                if score > best_score:
                    best_score = score
                    art = (item.get("artworkUrl100") or "").replace("100x100bb", "600x600bb")
                    best = {
                        "previewUrl": prev,
                        "appleMusicUrl": item.get("trackViewUrl"),
                        "itunesTrackName": t_name,
                        "itunesArtistName": a_name,
                        "itunesArtwork": art or None,
                    }
            if best:
                return best
        except Exception:
            continue
    return None


def search_youtube_mv(artist: str, title: str, allow_cover: bool = False) -> dict | None:
    """Search YouTube for official MV / Official Audio with strict title verification."""
    clean_title = re.sub(r"[（(][^）)]*[）)]", "", title or "").strip() or title
    clean_artist = re.sub(r"[（(][^）)]*[）)]", "", artist or "").strip() or artist
    a_toks = artist_tokens(clean_artist)
    primary_a = a_toks[0] if a_toks else clean_artist

    q = f"{primary_a} {clean_title} Official MV"
    if allow_cover:
        q = f"{primary_a} {clean_title}"

    url = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q})
    try:
        raw, _ = http_get(url, timeout=14)
        html = raw.decode("utf-8", errors="ignore")
        m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});</script>", html, re.S)
        if not m:
            m = re.search(r"ytInitialData\"\s*:\s*(\{.*?\})\s*,\s*\"", html, re.S)
        if not m:
            return None
        data = json.loads(m.group(1))

        # Traverse videoRenderer entries
        videos = []

        def walk(obj):
            if isinstance(obj, dict):
                if "videoRenderer" in obj:
                    videos.append(obj["videoRenderer"])
                    return
                for v in obj.values():
                    walk(v)
            elif isinstance(obj, list):
                for v in obj:
                    walk(v)

        walk(data)
        best = None
        best_score = -1
        for vr in videos[:12]:
            vid = vr.get("videoId")
            if not vid:
                continue
            runs = (vr.get("title") or {}).get("runs") or []
            vtitle = "".join(r.get("text", "") for r in runs)
            owner_runs = (vr.get("ownerText") or {}).get("runs") or []
            channel = "".join(r.get("text", "") for r in owner_runs)
            low_vt = vtitle.lower()

            if not title_matches(clean_title, vtitle):
                continue
            # Must also match artist in title or channel
            if not artist_matches(clean_artist, channel, vtitle):
                continue
            # Reject karaoke / cover / reaction unless allowed
            if not allow_cover:
                if any(
                    bad in low_vt
                    for bad in ("cover", "翻唱", "karaoke", "ktv", "伴奏", "教學", "reaction", "吉他譜", "鋼琴")
                ):
                    continue
            score = 10
            if any(k in low_vt for k in ("official music video", "official mv", "官方mv", "官方版", "完整版mv", "music video")):
                score += 40
            elif any(k in low_vt for k in ("official audio", "lyric video", "歌詞版", "mv")):
                score += 20
            if " - topic" in channel.lower() or "official" in channel.lower() or "音樂" in channel or "唱片" in channel:
                score += 15
            if score > best_score:
                best_score = score
                best = {
                    "youtubeId": vid,
                    "youtubeUrl": f"https://www.youtube.com/watch?v={vid}",
                    "youtubeTitle": vtitle,
                    "youtubeChannel": channel,
                }
        return best
    except Exception:
        return None


def collect_page_images(blocks: list[dict], prefix: str, tasks: list[tuple[str, str, dict]]):
    idx = 0

    def walk(bs):
        nonlocal idx
        for b in bs:
            if b.get("image") and b["image"].get("src"):
                idx += 1
                slug = f"{prefix}-img-{idx:02d}"
                tasks.append((b["image"]["src"], slug, b["image"]))
            if b.get("children"):
                walk(b["children"])

    walk(blocks)


def main():
    with open(PARSED_PATH, encoding="utf-8") as f:
        data = json.load(f)

    cache = {}
    if CACHE_PATH.exists():
        try:
            cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    overrides = {}
    if OVERRIDES_PATH.exists():
        try:
            overrides = json.loads(OVERRIDES_PATH.read_text(encoding="utf-8"))
        except Exception:
            overrides = {}

    # 1. Collect ALL Notion images to download locally
    img_tasks: list[tuple[str, str, callable]] = []

    def bind_key(obj: dict, key: str):
        def setter(local_path: str | None):
            if local_path:
                obj[key] = local_path
        return setter

    # Page covers
    for page_key in ("entrance", "credit", "mixing", "mastering", "gear"):
        p = data[page_key]
        if p.get("coverOriginalUrl"):
            img_tasks.append((p["coverOriginalUrl"], f"cover-{page_key}", bind_key(p, "coverImage")))

    # Entrance banners & otherInfo images
    for bi, b in enumerate(data["entrance"]["hireBanners"], 1):
        img_tasks.append((b["image"]["src"], f"entrance-banner-{bi:02d}", bind_key(b["image"], "localSrc")))
    extra_imgs = []
    collect_page_images(data["entrance"]["otherInfoBlocks"], "entrance-other", extra_imgs)
    collect_page_images(data["mixing"]["blocks"], "mixing", extra_imgs)
    collect_page_images(data["mastering"]["blocks"], "mastering", extra_imgs)
    for url, slug, target_obj in extra_imgs:
        img_tasks.append((url, slug, bind_key(target_obj, "localSrc")))

    for bi, b in enumerate(data["credit"]["topBanners"], 1):
        img_tasks.append((b["image"]["src"], f"credit-banner-{bi:02d}", bind_key(b["image"], "localSrc")))

    # All release album covers (use stable Notion blockId slug so reordering/inserts never shift covers!)
    for rel in data["credit"]["releases"]:
        if rel.get("coverOriginalUrl"):
            clean_bid = (rel.get("blockId") or rel["id"]).replace("-", "")[:16]
            img_tasks.append((rel["coverOriginalUrl"], f"blk-{clean_bid}", bind_key(rel, "coverImage")))

    print(f"Downloading {len(img_tasks)} Notion images locally...")
    ok_imgs = 0
    fail_imgs = []

    def run_img(item):
        url, slug, setter = item
        local = download_image(url, slug)
        return slug, url, local, setter

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as ex:
        for slug, url, local, setter in ex.map(run_img, img_tasks):
            if local:
                setter(local)
                ok_imgs += 1
            else:
                fail_imgs.append((slug, url))

    print(f"Images downloaded: {ok_imgs}/{len(img_tasks)} (failed: {len(fail_imgs)})")

    # 2. Enrich ALL tracks with iTunes 30s previews + YouTube MVs
    # Also prepare representative title-track lookups for full-album releases with 0 explicit tracks
    enrich_jobs = []
    for rel in data["credit"]["releases"]:
        is_vtuber = rel["category"] == "VTuber"
        is_podcast_or_film = rel["category"] in ("Podcast", "電影・遊戲・影視")
        if rel["tracks"]:
            for t in rel["tracks"]:
                enrich_jobs.append(("track", rel, t, is_vtuber, is_podcast_or_film))
        elif rel["category"] in ("唱片混音", "唱片 Mastering") and rel["albumTitle"] != rel["artist"]:
            # Create a representative full-album preview entry (NOT altering original rawLines!)
            enrich_jobs.append(("album_sample", rel, None, False, False))

    print(f"Enriching {len(enrich_jobs)} track/album items (iTunes 30s preview + YouTube MV)...")

    def enrich_one(job):
        kind, rel, t, is_vtuber, is_pf = job
        if kind == "track":
            artist = t["artist"] or rel["artist"]
            title = t["title"]
            album = rel["albumTitle"]
            ckey = f"t::{artist}::{title}"
            cached = cache.get(ckey)
            if not cached:
                it = None if is_pf else search_itunes_track(artist, title, album)
                yt = None
                if not t.get("youtubeId"):
                    yt = search_youtube_mv(artist, title, allow_cover=is_vtuber)
                cached = {"itunes": it, "youtube": yt}
            return kind, rel, t, ckey, cached
        else:
            artist = rel["artist"]
            album = rel["albumTitle"]
            ckey = f"a::{artist}::{album}"
            cached = cache.get(ckey)
            if not cached:
                it = search_itunes_track(artist, album, album)
                yt = search_youtube_mv(artist, album, allow_cover=False)
                cached = {"itunes": it, "youtube": yt}
            return kind, rel, None, ckey, cached

    done_cnt = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(enrich_one, j) for j in enrich_jobs]
        for fut in concurrent.futures.as_completed(futs):
            kind, rel, t, ckey, res = fut.result()
            cache[ckey] = res
            done_cnt += 1
            if done_cnt % 60 == 0 or done_cnt == len(enrich_jobs):
                print(f"  Enriched {done_cnt}/{len(enrich_jobs)}...")

            it = res.get("itunes")
            yt = res.get("youtube")

            if kind == "track":
                if it and it.get("previewUrl"):
                    t["previewUrl"] = it["previewUrl"]
                    t["appleMusicUrl"] = it.get("appleMusicUrl")
                    t["itunesArtwork"] = it.get("itunesArtwork")
                if not t.get("youtubeId") and yt and yt.get("youtubeId"):
                    t["youtubeId"] = yt["youtubeId"]
                    t["youtubeUrl"] = yt["youtubeUrl"]
                    t["youtubeTitle"] = yt.get("youtubeTitle")
                # Determine matchSource
                has_p = bool(t.get("previewUrl"))
                has_y = bool(t.get("youtubeId"))
                if has_p and has_y:
                    t["matchSource"] = "both"
                elif has_p:
                    t["matchSource"] = "itunes"
                elif has_y:
                    t["matchSource"] = "youtube"
                else:
                    t["matchSource"] = "none"

                # Apply manual overrides if any
                ov = overrides.get(t["id"])
                if ov:
                    t.update(ov)
            else:
                # Full-album release representative preview
                if (it and it.get("previewUrl")) or (yt and yt.get("youtubeId")):
                    rel["albumPreview"] = {
                        "title": (it or {}).get("itunesTrackName") or rel["albumTitle"],
                        "artist": rel["artist"],
                        "previewUrl": (it or {}).get("previewUrl"),
                        "appleMusicUrl": (it or {}).get("appleMusicUrl"),
                        "youtubeId": (yt or {}).get("youtubeId"),
                        "youtubeUrl": (yt or {}).get("youtubeUrl"),
                    }

    # Save cache
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3. For releases WITHOUT a Notion cover image, fetch official iTunes artwork or YouTube thumbnail if available!
    fallback_cover_tasks = []
    for rel in data["credit"]["releases"]:
        if rel.get("coverImage"):
            continue
        fallback_url = None
        # Check iTunes artwork from first track
        for t in rel["tracks"]:
            if t.get("itunesArtwork"):
                fallback_url = t["itunesArtwork"]
                break
        # Or YouTube hqdefault thumbnail
        if not fallback_url:
            vid = rel.get("videoYoutubeId") or next((t.get("youtubeId") for t in rel["tracks"] if t.get("youtubeId")), None)
            if vid:
                fallback_url = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        if fallback_url:
            clean_bid = (rel.get("blockId") or rel["id"]).replace("-", "")[:16]
            fallback_cover_tasks.append((fallback_url, f"blk-{clean_bid}", bind_key(rel, "coverImage")))

    if fallback_cover_tasks:
        print(f"Downloading {len(fallback_cover_tasks)} fallback covers for text/video-only releases...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            for slug, url, local, setter in ex.map(run_img, fallback_cover_tasks):
                if local:
                    setter(local)

    # 3.5 Enrich all Notion bookmark blocks with Open Graph thumbnail, favicon, title & description
    bookmark_nodes: list[dict] = []

    def collect_bookmarks(obj):
        if isinstance(obj, dict):
            if obj.get("type") == "bookmark" and isinstance(obj.get("bookmark"), dict):
                if obj["bookmark"].get("href"):
                    bookmark_nodes.append(obj["bookmark"])
            for v in obj.values():
                collect_bookmarks(v)
        elif isinstance(obj, list):
            for x in obj:
                collect_bookmarks(x)

    collect_bookmarks(data)
    unique_bm_urls = list(dict.fromkeys(bm["href"] for bm in bookmark_nodes))
    if unique_bm_urls:
        print(f"Enriching {len(unique_bm_urls)} unique bookmark previews (OG thumbnail & favicon)...")
        bm_dirty = False
        for bm_url in unique_bm_urls:
            bkey = f"bm::{bm_url}"
            meta = cache.get(bkey)
            if not meta:
                og = fetch_bookmark_og(bm_url)
                h = hashlib.sha1(bm_url.encode("utf-8")).hexdigest()[:12]
                local_img = download_image(og.get("imageUrl"), f"bm-{h}", min_bytes=500) if og.get("imageUrl") else None
                local_fav = download_image(og.get("faviconUrl"), f"bmfav-{h}", min_bytes=64) if og.get("faviconUrl") else None
                meta = {
                    "title": og.get("title"),
                    "description": og.get("description"),
                    "image": local_img,
                    "favicon": local_fav,
                    "imageUrl": og.get("imageUrl"),
                    "faviconUrl": og.get("faviconUrl"),
                }
                cache[bkey] = meta
                bm_dirty = True
            else:
                # Re-ensure cached local files exist on disk if imageUrl/faviconUrl present
                h = hashlib.sha1(bm_url.encode("utf-8")).hexdigest()[:12]
                if meta.get("imageUrl") and not meta.get("image"):
                    meta["image"] = download_image(meta["imageUrl"], f"bm-{h}", min_bytes=500)
                    bm_dirty = True
                if meta.get("faviconUrl") and not meta.get("favicon"):
                    meta["favicon"] = download_image(meta["faviconUrl"], f"bmfav-{h}", min_bytes=64)
                    bm_dirty = True

        if bm_dirty:
            CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")

        for bm in bookmark_nodes:
            meta = cache.get(f"bm::{bm['href']}") or {}
            if meta.get("title") and (not bm.get("title") or bm["title"].startswith("http")):
                bm["title"] = meta["title"]
            if meta.get("description") and not bm.get("description"):
                bm["description"] = meta["description"]
            if meta.get("image"):
                bm["image"] = meta["image"]
            if meta.get("favicon"):
                bm["favicon"] = meta["favicon"]

    # 4. Write final site-data.json and detailed enrichment report
    OUT_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_DATA_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    all_tracks = [t for r in data["credit"]["releases"] for t in r["tracks"]]
    n_total = len(all_tracks)
    n_prev = sum(1 for t in all_tracks if t.get("previewUrl"))
    n_yt = sum(1 for t in all_tracks if t.get("youtubeId"))
    n_playable = sum(1 for t in all_tracks if t.get("previewUrl") or t.get("youtubeId"))
    n_alb_prev = sum(1 for r in data["credit"]["releases"] if r.get("albumPreview"))
    n_covers = sum(1 for r in data["credit"]["releases"] if r.get("coverImage"))

    report = {
        "totalReleases": len(data["credit"]["releases"]),
        "releasesWithCover": n_covers,
        "failedNotionImages": fail_imgs,
        "totalTracks": n_total,
        "tracksWithItunesPreview": n_prev,
        "tracksWithYoutubeMV": n_yt,
        "tracksPlayableTotal": n_playable,
        "fullAlbumRepresentativePreviews": n_alb_prev,
        "unmatchedTracks": [
            {"id": t["id"], "artist": t["artist"], "title": t["title"], "release": r["albumTitle"], "category": r["category"]}
            for r in data["credit"]["releases"]
            for t in r["tracks"]
            if not t.get("previewUrl") and not t.get("youtubeId")
        ],
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== ENRICHMENT SUMMARY ===")
    print(f"Releases with covers: {n_covers}/{len(data['credit']['releases'])}")
    print(f"Tracks total: {n_total}")
    print(f"  - With 30s audio preview (iTunes): {n_prev}")
    print(f"  - With YouTube MV embed: {n_yt}")
    print(f"  - Total playable (audio OR YouTube): {n_playable}/{n_total} ({n_playable/max(1,n_total)*100:.1f}%)")
    print(f"  - Full-album releases with representative preview: {n_alb_prev}")
    print(f"  - Remaining unmatched tracks: {len(report['unmatchedTracks'])}")


if __name__ == "__main__":
    main()
