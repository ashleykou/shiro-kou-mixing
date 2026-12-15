#!/usr/bin/env python3
"""
Automatically expand full-album Credit releases (mentioning 全專輯 / 全曲目 / 專輯 Re-Master / 【...】專輯
with 0 explicit tracks listed in Notion) by fetching the complete official album tracklist
from Apple iTunes Album Lookup API (with 30s audio previews) and enriching YouTube MVs.

Caches results in data/album-tracklists-cache.json and updates public/data/site-data.json.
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
ALBUM_CACHE_PATH = ROOT / "data" / "album-tracklists-cache.json"
REPORT_PATH = ROOT / "data" / "enrichment-report.json"


def is_full_album_candidate(rel: dict) -> bool:
    if rel.get("category") not in ("唱片混音", "唱片 Mastering"):
        return False
    if len(rel.get("tracks") or []) > 0:
        return False
    raw = " ".join(x.get("text", "") for x in (rel.get("rawLines") or []))
    if not raw.strip():
        return False
    return any(k in raw for k in ("全專輯", "全曲目", "專輯 Re-Master", "專輯"))


T2S_MAP = str.maketrans(
    "驛動後緣乾獨讓紅約會愛遊樂覺遠樣擾風純粹來國廣飛華歡對派隊舊燦爛為這個們時間夢裡說聽開關點聲響誰還與從無過當總該給別恆瑋禮傑軒凱麗書盡歷臺萬體發這點線實氣壓錄音師遙",
    "驿动后缘干独让红约会爱游乐觉远样扰风纯粹来国广飞华欢对派队旧灿烂为这个们时间梦里说听开关点声响谁还与从无过当总该给别恒玮礼杰轩凯丽书尽历台万体发这点线实气压录音师遥",
)


def norm_zh(s: str) -> str:
    s = E.compact_str(s).translate(T2S_MAP)
    s = s.replace("病例", "病历").replace("ii", "2").replace("i", "1").replace("。", "").replace("・", "")
    return s


def album_title_matches(query_album: str, cand_album: str) -> bool:
    qa = norm_zh(query_album)
    ca = norm_zh(cand_album)
    if not qa or not ca:
        return False
    if qa == ca:
        return True
    if len(qa) >= 2 and (qa in ca or ca in qa):
        return True
    # Single-character album title like 《愛》 / 《旅》: match exact stripped title (before parentheses)
    ca_base = norm_zh(re.sub(r"[（(][^）)]*[）)]", "", cand_album or ""))
    if qa == ca_base:
        return True
    return False


_ARTIST_ALBUMS_MEMO: dict[tuple[str, str], list[dict]] = {}


def lookup_itunes_album_tracks(artist: str, album: str) -> dict | None:
    clean_album = re.sub(r"[（(][^）)]*[）)]", "", album or "").strip() or album
    clean_artist = re.sub(r"[（(][^）)]*[）)]", "", artist or "").strip() or artist
    a_toks = E.artist_tokens(clean_artist)
    primary_a = a_toks[0] if a_toks else clean_artist
    s_album = clean_album.translate(T2S_MAP)

    queries = [
        (f"{primary_a}", "TW"),
        (f"{primary_a} {s_album}", "TW"),
        (f"{primary_a} {clean_album}", "TW"),
        (f"{s_album}", "TW"),
    ]

    collection = None
    found_country = "TW"

    for q, country in queries:
        mkey = (q, country)
        if mkey in _ARTIST_ALBUMS_MEMO:
            items = _ARTIST_ALBUMS_MEMO[mkey]
        else:
            url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
                {"term": q, "country": country, "media": "music", "entity": "album", "limit": 60}
            )
            items = []
            try:
                raw, _ = E.http_get(url, timeout=14)
                res = json.loads(raw.decode("utf-8", errors="ignore"))
                items = res.get("results", [])
                _ARTIST_ALBUMS_MEMO[mkey] = items
            except Exception as exc:
                if "403" in str(exc) or "429" in str(exc):
                    time.sleep(5.0)
            time.sleep(1.2)

        best = None
        best_score = -1
        for item in items:
            cname = item.get("collectionName", "")
            aname = item.get("artistName", "")
            tcount = item.get("trackCount", 0)
            if tcount < 2:
                continue
            if not album_title_matches(clean_album, cname):
                continue
            a_ok = E.artist_matches(clean_artist, aname, cname)
            exact_alb = norm_zh(clean_album) == norm_zh(re.sub(r"[（(][^）)]*[）)]", "", cname))
            if not a_ok and not (len(a_toks) >= 3 and exact_alb):
                continue
            score = 0
            if exact_alb:
                score += 60
            if a_ok:
                score += 40
            if "2025" in cname and "remaster" in cname.lower():
                score += 45
            elif "remaster" in cname.lower():
                score += 20
            if "精選" in cname or "精选" in cname:
                if "精選" not in clean_album:
                    score -= 40
            if score > best_score:
                best_score = score
                best = item
        if best:
            collection = best
            found_country = country
            break

    if not collection:
        return None

    cid = collection.get("collectionId")
    time.sleep(1.2)
    lookup_url = "https://itunes.apple.com/lookup?" + urllib.parse.urlencode(
        {"id": cid, "entity": "song", "country": found_country}
    )
    try:
        raw, _ = E.http_get(lookup_url, timeout=16)
        res = json.loads(raw.decode("utf-8", errors="ignore"))
        songs = [
            x
            for x in res.get("results", [])
            if x.get("wrapperType") == "track" and x.get("kind") == "song"
        ]
        songs.sort(key=lambda x: (x.get("discNumber", 1), x.get("trackNumber", 0)))
        if not songs:
            return None
        return {
            "source": "itunes",
            "collectionId": cid,
            "collectionName": collection.get("collectionName"),
            "artistName": collection.get("artistName"),
            "collectionViewUrl": collection.get("collectionViewUrl"),
            "tracks": [
                {
                    "title": s.get("trackName", "").strip(),
                    "artist": s.get("artistName", artist).strip(),
                    "previewUrl": s.get("previewUrl"),
                    "appleMusicUrl": s.get("trackViewUrl"),
                    "trackNumber": s.get("trackNumber"),
                }
                for s in songs
                if (s.get("trackName") or "").strip()
            ],
        }
    except Exception:
        return None


def lookup_spotify_embed_tracks(spotify_url: str) -> dict | None:
    """Fallback for albums with a Spotify album link in Notion (reads public Spotify embed tracklist)."""
    m = re.search(r"open\.spotify\.com/album/([A-Za-z0-9]+)", spotify_url or "")
    if not m:
        return None
    aid = m.group(1)
    url = f"https://open.spotify.com/embed/album/{aid}"
    try:
        raw, _ = E.http_get(url, timeout=14)
        html = raw.decode("utf-8", errors="ignore")
        nm = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
        if not nm:
            return None
        nd = json.loads(nm.group(1))
        ent = (((nd.get("props") or {}).get("pageProps") or {}).get("state") or {}).get("data", {}).get("entity", {})
        tlist = ent.get("trackList") or []
        if not tlist:
            return None
        return {
            "source": "spotify_embed",
            "collectionName": ent.get("name"),
            "tracks": [
                {
                    "title": t.get("title", "").strip(),
                    "artist": t.get("subtitle", "").strip(),
                    "previewUrl": (t.get("audioPreview") or {}).get("url"),
                    "appleMusicUrl": None,
                }
                for t in tlist
                if (t.get("title") or "").strip()
            ],
        }
    except Exception:
        return None


def main():
    E.http_get("https://itunes.apple.com/search?term=test&limit=1", timeout=5)
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    cache = json.loads(ALBUM_CACHE_PATH.read_text(encoding="utf-8")) if ALBUM_CACHE_PATH.exists() else {}

    candidates = [r for r in data["credit"]["releases"] if is_full_album_candidate(r)]
    print(f"Found {len(candidates)} full-album releases without explicit tracklists.")

    expanded_albums = 0
    total_added_tracks = 0
    unmatched_albums = []

    for idx, rel in enumerate(candidates, 1):
        artist = rel["artist"]
        album = rel["albumTitle"]
        ckey = f"{artist}::{album}"
        alb_info = cache.get(ckey)

        if not alb_info:
            alb_info = lookup_itunes_album_tracks(artist, album)
            # Check Notion segments for a Spotify album link if iTunes didn't find it
            if not alb_info:
                for line in rel.get("rawLines") or []:
                    for seg in line.get("segments") or []:
                        if seg.get("href") and "open.spotify.com/album/" in seg["href"]:
                            alb_info = lookup_spotify_embed_tracks(seg["href"])
                            if alb_info:
                                break
            if alb_info:
                cache[ckey] = alb_info

        if alb_info and alb_info.get("tracks"):
            new_tracks = []
            for ti, tr in enumerate(alb_info["tracks"], 1):
                new_tracks.append(
                    {
                        "id": f"{rel['id']}-a{ti}",
                        "title": tr["title"],
                        "displayText": f"《{tr['title']}》",
                        "artist": tr.get("artist") or artist,
                        "notionHref": None,
                        "youtubeId": tr.get("youtubeId"),
                        "youtubeUrl": tr.get("youtubeUrl"),
                        "previewUrl": tr.get("previewUrl"),
                        "appleMusicUrl": tr.get("appleMusicUrl"),
                        "matchSource": "itunes" if tr.get("previewUrl") else "none",
                        "autoExpanded": True,
                    }
                )
            rel["tracks"] = new_tracks
            rel["autoExpandedAlbum"] = True
            # Remove single-track albumPreview now that full album tracks exist
            rel.pop("albumPreview", None)
            expanded_albums += 1
            total_added_tracks += len(new_tracks)
            print(f"  [{idx}/{len(candidates)}] Expanded {artist}【{album}】 -> {len(new_tracks)} tracks ({alb_info['source']})")
        else:
            unmatched_albums.append((rel["id"], artist, album))
            print(f"  [{idx}/{len(candidates)}] No album match: {artist}【{album}】")

    # Also enrich newly expanded tracks with YouTube MVs (in parallel, using fast YouTube lookup)
    yt_jobs = [
        (rel, t)
        for rel in candidates
        for t in rel.get("tracks") or []
        if t.get("autoExpanded") and not t.get("youtubeId")
    ]
    if yt_jobs:
        print(f"Enriching {len(yt_jobs)} expanded album tracks with YouTube MV / Official Audio...")

        def yt_one(pair):
            rel, t = pair
            res = E.search_youtube_mv(t["artist"] or rel["artist"], t["title"], allow_cover=False)
            return rel, t, res

        yt_found = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            for rel, t, res in ex.map(yt_one, yt_jobs):
                if res and res.get("youtubeId"):
                    t["youtubeId"] = res["youtubeId"]
                    t["youtubeUrl"] = res["youtubeUrl"]
                    t["youtubeTitle"] = res.get("youtubeTitle")
                    yt_found += 1
                has_p = bool(t.get("previewUrl"))
                has_y = bool(t.get("youtubeId"))
                t["matchSource"] = "both" if (has_p and has_y) else ("itunes" if has_p else ("youtube" if has_y else "none"))
        print(f"Matched YouTube embeds for {yt_found}/{len(yt_jobs)} expanded tracks.")

        # Persist youtubeIds back into album cache
        for rel in candidates:
            ckey = f"{rel['artist']}::{rel['albumTitle']}"
            if ckey in cache and rel.get("tracks"):
                by_title = {t["title"]: t for t in rel["tracks"]}
                for tr in cache[ckey]["tracks"]:
                    mt = by_title.get(tr["title"])
                    if mt and mt.get("youtubeId"):
                        tr["youtubeId"] = mt["youtubeId"]
                        tr["youtubeUrl"] = mt["youtubeUrl"]

    ALBUM_CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    DATA_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    all_tracks = [t for r in data["credit"]["releases"] for t in r["tracks"]]
    n_total = len(all_tracks)
    n_prev = sum(1 for t in all_tracks if t.get("previewUrl"))
    n_yt = sum(1 for t in all_tracks if t.get("youtubeId"))
    n_playable = sum(1 for t in all_tracks if t.get("previewUrl") or t.get("youtubeId"))

    if REPORT_PATH.exists():
        rep = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        rep.update(
            {
                "totalTracks": n_total,
                "tracksWithAudioPreview": n_prev,
                "tracksWithYoutubeMV": n_yt,
                "tracksPlayableTotal": n_playable,
                "expandedFullAlbums": expanded_albums,
                "unmatchedFullAlbums": unmatched_albums,
            }
        )
        REPORT_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== FULL ALBUM EXPANSION SUMMARY ===")
    print(f"Expanded full albums: {expanded_albums}/{len(candidates)} (+{total_added_tracks} tracks)")
    print(f"Total tracks across site: {n_total}")
    print(f"  - With 30s audio preview: {n_prev}")
    print(f"  - With YouTube MV embed: {n_yt}")
    print(f"  - Total playable: {n_playable}/{n_total} ({n_playable/max(1,n_total)*100:.1f}%)")
    if unmatched_albums:
        print(f"Unmatched full albums ({len(unmatched_albums)}):", unmatched_albums)


if __name__ == "__main__":
    main()
