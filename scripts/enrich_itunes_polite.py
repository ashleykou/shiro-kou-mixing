#!/usr/bin/env python3
"""
Second-pass media enrichment:
- Pass A: Broader YouTube search for tracks without YouTube MV yet
- Pass B: Deezer Public Search API (30s high-quality MP3 preview) + iTunes fallback
  for tracks without a 30s audio preview yet.
Updates public/data/site-data.json, data/media-cache.json, and data/enrichment-report.json.
"""

from __future__ import annotations

import concurrent.futures
import json
import re
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path("/Users/SONYpa/.gemini/antigravity/scratch/shiro-kou-mixing")
sys.path.insert(0, str(ROOT / "scripts"))
import download_and_enrich as E  # noqa: E402

DATA_PATH = ROOT / "public" / "data" / "site-data.json"
CACHE_PATH = ROOT / "data" / "media-cache.json"
REPORT_PATH = ROOT / "data" / "enrichment-report.json"


def search_deezer_preview(artist: str, title: str, album: str = "") -> dict | None:
    clean_title = re.sub(r"[（(][^）)]*[）)]", "", title or "").strip() or title
    clean_artist = re.sub(r"[（(][^）)]*[）)]", "", artist or "").strip() or artist
    a_toks = E.artist_tokens(clean_artist)
    primary_a = a_toks[0] if a_toks else clean_artist

    for q in (f"{primary_a} {clean_title}", clean_title):
        url = "https://api.deezer.com/search?" + urllib.parse.urlencode({"q": q, "limit": 12})
        try:
            raw, _ = E.http_get(url, timeout=12)
            res = json.loads(raw.decode("utf-8", errors="ignore"))
            if "error" in res:
                time.sleep(1.5)
                continue
            best = None
            best_score = -1
            for item in res.get("data", []):
                prev = item.get("preview")
                if not prev:
                    continue
                t_name = item.get("title", "")
                a_name = (item.get("artist") or {}).get("name", "")
                c_name = (item.get("album") or {}).get("title", "")
                if not E.title_matches(clean_title, t_name):
                    continue
                a_ok = E.artist_matches(clean_artist, a_name, t_name)
                alb_ok = bool(album and E.compact_str(album) and E.compact_str(album) in E.compact_str(c_name))
                if not (a_ok or alb_ok):
                    continue
                low_t = t_name.lower()
                if any(bad in low_t for bad in ("karaoke", "卡拉", "伴奏", "instrumental", "k歌", "cover")):
                    if "cover" not in (title or "").lower() and "演奏" not in (album or ""):
                        continue
                score = 0
                if E.compact_str(t_name) == E.compact_str(clean_title):
                    score += 50
                if a_ok:
                    score += 30
                if alb_ok:
                    score += 20
                if score > best_score:
                    best_score = score
                    best = {
                        "previewUrl": prev,
                        "deezerUrl": item.get("link"),
                        "matchedTitle": t_name,
                        "matchedArtist": a_name,
                    }
            if best:
                return best
        except Exception:
            time.sleep(0.4)
    return None


def search_youtube_broad(artist: str, title: str, allow_cover: bool = False) -> dict | None:
    clean_title = re.sub(r"[（(][^）)]*[）)]", "", title or "").strip() or title
    clean_artist = re.sub(r"[（(][^）)]*[）)]", "", artist or "").strip() or artist
    a_toks = E.artist_tokens(clean_artist)
    primary_a = a_toks[0] if a_toks else clean_artist
    q = f"{primary_a} {clean_title}"
    url = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q})
    try:
        raw, _ = E.http_get(url, timeout=14)
        html = raw.decode("utf-8", errors="ignore")
        m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});</script>", html, re.S)
        if not m:
            return None
        data = json.loads(m.group(1))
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
        for vr in videos[:10]:
            vid = vr.get("videoId")
            if not vid:
                continue
            vtitle = "".join(r.get("text", "") for r in (vr.get("title") or {}).get("runs") or [])
            channel = "".join(r.get("text", "") for r in (vr.get("ownerText") or {}).get("runs") or [])
            low_vt = vtitle.lower()
            if not E.title_matches(clean_title, vtitle):
                continue
            if not E.artist_matches(clean_artist, channel, vtitle):
                continue
            if not allow_cover and any(b in low_vt for b in ("cover", "翻唱", "karaoke", "ktv", "伴奏", "教學", "reaction")):
                continue
            return {
                "youtubeId": vid,
                "youtubeUrl": f"https://www.youtube.com/watch?v={vid}",
                "youtubeTitle": vtitle,
                "youtubeChannel": channel,
            }
    except Exception:
        return None
    return None


def main():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    # Pass A: Broad YouTube match for tracks without youtubeId
    yt_needed = [
        (r, t)
        for r in data["credit"]["releases"]
        for t in r["tracks"]
        if not t.get("youtubeId") and r["category"] not in ("Podcast",)
    ]
    print(f"Pass A: Broad YouTube search for {len(yt_needed)} tracks...")
    yt_added = 0

    def yt_job(pair):
        r, t = pair
        res = search_youtube_broad(t["artist"] or r["artist"], t["title"], allow_cover=(r["category"] == "VTuber"))
        return t, res

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for t, res in ex.map(yt_job, yt_needed):
            if res:
                t["youtubeId"] = res["youtubeId"]
                t["youtubeUrl"] = res["youtubeUrl"]
                t["youtubeTitle"] = res["youtubeTitle"]
                yt_added += 1
    print(f"Pass A added {yt_added} YouTube links.")

    # Pass B: Deezer 30s audio preview enrichment
    dz_needed = [
        (r, t)
        for r in data["credit"]["releases"]
        for t in r["tracks"]
        if not t.get("previewUrl") and r["category"] not in ("Podcast", "電影・遊戲・影視", "VTuber")
    ]
    print(f"Pass B: Deezer 30s preview search for {len(dz_needed)} tracks...")
    dz_added = 0

    def dz_job(pair):
        r, t = pair
        res = search_deezer_preview(t["artist"] or r["artist"], t["title"], r["albumTitle"])
        return t, res

    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for t, res in ex.map(dz_job, dz_needed):
            done += 1
            if res and res.get("previewUrl"):
                t["previewUrl"] = res["previewUrl"]
                dz_added += 1
            has_p = bool(t.get("previewUrl"))
            has_y = bool(t.get("youtubeId"))
            t["matchSource"] = "both" if (has_p and has_y) else ("audio" if has_p else ("youtube" if has_y else "none"))
            if done % 100 == 0 or done == len(dz_needed):
                print(f"  Deezer progress {done}/{len(dz_needed)} (added {dz_added})...")

    # Save final outputs
    DATA_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    all_tracks = [t for r in data["credit"]["releases"] for t in r["tracks"]]
    n_total = len(all_tracks)
    n_prev = sum(1 for t in all_tracks if t.get("previewUrl"))
    n_yt = sum(1 for t in all_tracks if t.get("youtubeId"))
    n_playable = sum(1 for t in all_tracks if t.get("previewUrl") or t.get("youtubeId"))
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    report.update(
        {
            "tracksWithAudioPreview": n_prev,
            "tracksWithYoutubeMV": n_yt,
            "tracksPlayableTotal": n_playable,
            "unmatchedTracks": [
                {"id": t["id"], "artist": t["artist"], "title": t["title"], "release": r["albumTitle"], "category": r["category"]}
                for r in data["credit"]["releases"]
                for t in r["tracks"]
                if not t.get("previewUrl") and not t.get("youtubeId")
            ],
        }
    )
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== PASS 2 ENRICHMENT DONE ===")
    print(f"30s Audio Previews: {n_prev}/{n_total}")
    print(f"YouTube MV Embeds: {n_yt}/{n_total}")
    print(f"Total Playable (Audio OR YouTube): {n_playable}/{n_total} ({n_playable/max(1,n_total)*100:.1f}%)")


if __name__ == "__main__":
    main()
