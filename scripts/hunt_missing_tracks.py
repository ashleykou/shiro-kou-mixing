#!/usr/bin/env python3
"""
Deep, strictly-verified media hunter for remaining non-ReMaster tracks missing
both iTunes 30s audio preview and YouTube MV embed.

Saves all verified hits directly into data/media-cache.json using the exact
cache keys used by download_and_enrich.py so they persist across future Notion syncs.
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path("/Users/SONYpa/.gemini/antigravity/scratch/shiro-kou-mixing")
sys.path.insert(0, str(ROOT / "scripts"))

import download_and_enrich as E  # noqa: E402

SITE_DATA_PATH = ROOT / "public" / "data" / "site-data.json"
CACHE_PATH = ROOT / "data" / "media-cache.json"

CHAR_FIXES = {
    "𤠣": "猴",
    "𢑥": "彙",
    "ㄧ": "一",
    "臺": "台",
    "’": "'",
    "‘": "'",
    "～": "~",
}

PHRASE_FIXES = {
    "自已": "自己",
    "沈迷": "沉迷",
    "叄拾堂": "參拾堂",
}

T2S_MAP = str.maketrans(
    "親愛聽說劇書陳飛學進樂隊東西給妳滿為麼與這還點後來夢頭發魚瞭解寧願鎖債寡婦傳奇傀儡謠癮交換媽媽說希望無這長笛鬍醫騙長難節衛團嚴浩翔馬嘉祺想飛煙霧彈叫化學猴零意識參拾堂強覺復聖光婕希熟強音輯凱琪美偷偷終極班嘉瑩彙筑威全鍾明軒六甲梁文音請愛苟翰假如曾遇見黃建為起熙沉迷浪漫邵倫變身甘影兩個月娘柯堡壇元帥浯島尾班機楊肅浩東港溫王爺像這款作伙早頓愛無止盡鋼琴演創作輯樹吳雲風鈴神木瞳結琥沒完沒了天宇拯救世界良給自己台頭殼",
    "亲爱听说剧书陈飞学进乐队东西给妳满为么与这还点后来梦头发鱼了解宁愿锁债寡妇传奇傀儡谣瘾交换妈妈说希望无这长笛胡医骗长难节卫团严浩翔马嘉祺想飞烟雾弹叫化学猴零意识参拾堂强觉复圣光婕希熟强音辑凯琪美偷偷终极班嘉莹汇筑威全钟明轩六甲梁文音请爱苟翰假如曾遇见黄建为起熙沉迷浪漫邵伦变身甘影两个月娘柯堡坛元帅浯岛尾班机杨肃浩东港温王爷像这款作伙早顿爱无止尽钢琴演创作辑树吴云风铃神木瞳结琥没完没了天宇拯救世界良给自己台头壳",
)


def fix_text(s: str) -> str:
    out = (s or "").strip()
    for k, v in CHAR_FIXES.items():
        out = out.replace(k, v)
    for k, v in PHRASE_FIXES.items():
        out = out.replace(k, v)
    return out


def to_s(s: str) -> str:
    return fix_text(s).translate(T2S_MAP)


def clean_compact(s: str) -> str:
    return E.compact_str(to_s(s))


def clean_artist_for_search(artist: str, display_text: str) -> str:
    # Handle compilation lines like "王凱琪《不完美最美》"
    m = re.match(r"^\s*([^\s《（(]+(?:\s+[^\s《（(]+)?)\s*《", display_text or "")
    if m and ("合輯" in (artist or "") or "原聲帶" in (artist or "")):
        cand = m.group(1).lstrip("●•・ ").strip()
        if cand:
            return fix_text(cand)
    a = fix_text(artist)
    # Remove parenthetical nicknames like （Q 毛老師）
    a_no_par = re.sub(r"[（(][^）)]*[）)]", " ", a).strip()
    a_no_par = re.sub(r"\s+", " ", a_no_par)
    return a_no_par or a


def title_variants(title: str) -> list[str]:
    t = fix_text(title)
    out = [t]
    # Strip leading/trailing quotes or brackets
    t2 = re.sub(r"^[「『\"']+|[」』\"']+$", "", t).strip()
    if t2 and t2 not in out:
        out.append(t2)
    # Strip parenthetical subtitles like (長笛版)
    t3 = re.sub(r"[（(][^）)]*[）)]", "", t2).strip()
    if t3 and t3 not in out:
        out.append(t3)
    # If bilingual (CJK + romanization / Japanese), add CJK-only or Latin-only prefix
    cjk_part = "".join(re.findall(r"[\u4e00-\u9fff]+", t3))
    lat_part = " ".join(re.findall(r"[A-Za-z0-9']+", t3)).strip()
    if cjk_part and len(cjk_part) >= 2 and cjk_part != t3 and len(t3) - len(cjk_part) >= 4:
        if cjk_part not in out:
            out.append(cjk_part)
    if lat_part and len(lat_part) >= 4 and lat_part != t3 and not cjk_part:
        if lat_part not in out:
            out.append(lat_part)
    # Special variant for 愈/越
    if "愈" in t:
        out.append(t.replace("愈", "越"))
    # Simplified Chinese
    ts = to_s(t3)
    if ts and ts not in out:
        out.append(ts)
    return [x for x in out if x]


def relaxed_artist_match(artist: str, cand_artist: str, cand_title: str = "") -> bool:
    a_fixed = fix_text(artist)
    tokens = E.artist_tokens(a_fixed)
    # Also add individual space-separated parts (e.g. "時代少年團 嚴浩翔 馬嘉祺" -> ["時代少年團", "嚴浩翔", "馬嘉祺"])
    for p in re.split(r"[\s&xX×/,]+", re.sub(r"[（(][^）)]*[）)]", " ", a_fixed)):
        p = p.strip()
        if len(p) >= 2 and p not in tokens:
            tokens.append(p)
    # Add nicknames inside parentheses like "Q 毛" / "Q毛"
    for m in re.findall(r"[（(]([^）)]+)[）)]", a_fixed):
        m_clean = m.replace("老師", "").strip()
        if len(m_clean) >= 2:
            tokens.append(m_clean)
    # Also add aliases for known bilingual / indie acts
    alias_map = {
        "陳柏州": ["Q毛", "Mr. Q", "Po-Chou"],
        "野東西": ["Wild Thing"],
        "喔！大樂團": ["Oldaband"],
        "老王樂隊": ["Your Woman Sleep With Others"],
        "煙霧彈樂團": ["Smoke Bomb", "煙霧彈"],
        "化學猴子": ["Chemical Monkeys", "化學猴子"],
        "六甲樂團": ["六甲", "梁文音"],
        "藤井樹": ["吳子雲", "藤井樹"],
        "神木與瞳": ["Y2J", "賴銘偉", "黃美珍"],
        "紅中": ["鍾明軒", "爽樂團紅中"],
        "潮間帶": ["Intertidal", "潮間帶"],
        "鬍子醫生": ["Dr. Beard", "鬍子醫生"],
        "大事件": ["Big Event", "大事件"],
        "A'N'D": ["AND", "A'N'D"],
        "Dears": ["安婕希", "小安", "簡廷芮"],
        "LYN 宣伶": ["宣伶", "LYN", "黃宣伶"],
    }
    for k, vals in alias_map.items():
        if k in a_fixed:
            tokens.extend(vals)

    hay = clean_compact(cand_artist) + " " + clean_compact(cand_title)
    for tok in tokens:
        ct = clean_compact(tok)
        if len(ct) < 2:
            continue
        if ct in hay:
            return True
    return False


def relaxed_title_match(query_titles: list[str], cand_title: str) -> bool:
    cc = clean_compact(cand_title)
    if not cc:
        return False
    for qt in query_titles:
        cq = clean_compact(qt)
        if not cq:
            continue
        if cq == cc:
            return True
        if len(cq) >= 2 and cq in cc:
            return True
        if len(cc) >= 2 and cc in cq and len(cc) >= len(cq) * 0.6:
            return True
    return False


def itunes_search(term: str, entity: str = "song", country: str = "tw", limit: int = 12) -> list[dict]:
    qs = urllib.parse.urlencode({"term": term, "media": "music", "entity": entity, "country": country, "limit": str(limit)})
    url = f"https://itunes.apple.com/search?{qs}"
    for attempt in range(3):
        try:
            raw, _ = E.http_get(url, timeout=14)
            return json.loads(raw.decode("utf-8")).get("results", [])
        except Exception as exc:
            if "403" in str(exc) or "429" in str(exc):
                time.sleep(2.5 * (attempt + 1))
            else:
                time.sleep(0.5)
    return []


def itunes_lookup_album(collection_id: int, country: str = "tw") -> list[dict]:
    url = f"https://itunes.apple.com/lookup?id={collection_id}&entity=song&country={country}&limit=50"
    for attempt in range(3):
        try:
            raw, _ = E.http_get(url, timeout=14)
            return [r for r in json.loads(raw.decode("utf-8")).get("results", []) if r.get("wrapperType") == "track"]
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return []


def hunt_itunes_album_tracks(artist: str, album: str) -> list[dict]:
    if not album or album == artist:
        return []
    a_clean = re.sub(r"[（(][^）)]*[）)]", " ", fix_text(artist)).strip()
    alb_clean = fix_text(album)
    for term in list(dict.fromkeys([f"{a_clean} {alb_clean}", f"{to_s(a_clean)} {to_s(alb_clean)}", alb_clean])):
        for country in ("tw", "us", "hk"):
            time.sleep(0.55)
            cols = itunes_search(term, entity="album", country=country, limit=8)
            for c in cols:
                cname = c.get("collectionName") or ""
                cart = c.get("artistName") or ""
                if relaxed_artist_match(artist, cart, cname) and relaxed_title_match(title_variants(album), cname):
                    cid = c.get("collectionId")
                    if cid:
                        time.sleep(0.55)
                        tracks = itunes_lookup_album(cid, country=country)
                        if tracks:
                            return tracks
    return []


def hunt_itunes_single(artist: str, title: str, album: str, display_text: str) -> dict | None:
    a_search = clean_artist_for_search(artist, display_text)
    t_vars = title_variants(title)
    queries = []
    for tv in t_vars[:3]:
        queries.append(f"{a_search} {tv}")
    if album and album != title and album != artist:
        queries.append(f"{a_search} {fix_text(album)} {t_vars[0]}")
    # Try Simplified Chinese too
    queries.append(f"{to_s(a_search)} {to_s(t_vars[0])}")
    queries = list(dict.fromkeys(q.strip() for q in queries if q.strip()))

    for q in queries[:4]:
        for country in ("tw", "us"):
            time.sleep(0.55)
            results = itunes_search(q, entity="song", country=country, limit=10)
            best = None
            best_score = -1
            for item in results:
                preview = item.get("previewUrl")
                if not preview:
                    continue
                tname = item.get("trackName") or ""
                aname = item.get("artistName") or ""
                cname = item.get("collectionName") or ""
                if not relaxed_title_match(t_vars, tname):
                    continue
                if not relaxed_artist_match(a_search, aname, tname + " " + cname) and not relaxed_artist_match(artist, aname, tname + " " + cname):
                    continue
                score = 10
                if clean_compact(tname) == clean_compact(t_vars[0]):
                    score += 8
                if album and clean_compact(album) in clean_compact(cname):
                    score += 5
                if any(b in tname.lower() for b in ("karaoke", "instrumental", "伴奏", "純音樂")) and "演奏" not in display_text:
                    score -= 10
                if score > best_score:
                    best_score = score
                    best = item
            if best and best_score >= 8:
                art = best.get("artworkUrl100") or ""
                if art:
                    art = art.replace("100x100bb", "600x600bb")
                return {
                    "previewUrl": best["previewUrl"],
                    "appleMusicUrl": best.get("trackViewUrl"),
                    "itunesTrackName": best.get("trackName"),
                    "itunesArtistName": best.get("artistName"),
                    "itunesArtwork": art or None,
                }
    return None


def hunt_youtube(artist: str, title: str, album: str, display_text: str) -> dict | None:
    a_search = clean_artist_for_search(artist, display_text)
    t_vars = title_variants(title)
    allow_cover = "cover" in (display_text or "").lower()
    is_instrumental = "演奏" in (display_text or "") or "interlude" in (title or "").lower()

    queries = []
    if allow_cover:
        queries.append(f"{a_search} {t_vars[0]} Cover")
    queries.append(f"{a_search} {t_vars[0]}")
    if len(t_vars) > 1 and t_vars[1] != t_vars[0]:
        queries.append(f"{a_search} {t_vars[1]}")
    if album and album != title and album != artist:
        queries.append(f"{a_search} {fix_text(album)} {t_vars[0]}")
    queries = list(dict.fromkeys(q.strip() for q in queries if q.strip()))

    for q in queries[:3]:
        time.sleep(0.45)
        qs = urllib.parse.urlencode({"search_query": q})
        url = f"https://www.youtube.com/results?{qs}"
        try:
            raw, _ = E.http_get(url, timeout=14)
            html = raw.decode("utf-8", errors="ignore")
        except Exception:
            continue
        m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});\s*</script>", html, re.S)
        if not m:
            continue
        try:
            j = json.loads(m.group(1))
        except Exception:
            continue

        videos = []
        def walk(obj):
            if isinstance(obj, dict):
                if "videoRenderer" in obj:
                    videos.append(obj["videoRenderer"])
                else:
                    for v in obj.values():
                        walk(v)
            elif isinstance(obj, list):
                for item in obj:
                    walk(item)
        walk(j)

        best = None
        best_score = -1
        for vr in videos[:15]:
            vid = vr.get("videoId")
            if not vid or len(vid) != 11:
                continue
            vtitle = "".join(r.get("text", "") for r in (vr.get("title") or {}).get("runs", []))
            chan = "".join(r.get("text", "") for r in (vr.get("ownerText") or {}).get("runs", []))
            vlow = vtitle.lower()
            clow = chan.lower()

            if not allow_cover and any(b in vlow for b in ("cover", "翻唱", "彈唱", "吉他教學", "鋼琴教學", "reaction", "反應", "教學")):
                continue
            if not is_instrumental and any(b in vlow for b in ("karaoke", "ktv", "伴奏", "純音樂", "卡拉ok")):
                continue
            if not relaxed_title_match(t_vars, vtitle):
                continue
            if not relaxed_artist_match(a_search, chan, vtitle) and not relaxed_artist_match(artist, chan, vtitle):
                continue

            score = 10
            if any(k in vlow for k in ("official", "mv", "音樂錄影帶", "官方", "audio")):
                score += 6
            if "- topic" in clow or "official" in clow or "唱片" in chan or "音樂" in chan or "music" in clow:
                score += 5
            if "shorts" in vlow:
                score -= 6
            if score > best_score:
                best_score = score
                best = {
                    "youtubeId": vid,
                    "youtubeUrl": f"https://www.youtube.com/watch?v={vid}",
                    "youtubeTitle": vtitle,
                    "youtubeChannel": chan,
                }
        if best and best_score >= 10:
            return best
    return None


def main():
    data = json.loads(SITE_DATA_PATH.read_text(encoding="utf-8"))
    cache = json.loads(CACHE_PATH.read_text(encoding="utf-8")) if CACHE_PATH.exists() else {}

    # Collect non-ReMaster missing tracks grouped by release
    missing_by_release: dict[str, tuple[dict, list[dict]]] = {}
    for rel in data["credit"]["releases"]:
        notes_txt = " ".join((n.get("text") or "") for n in (rel.get("notes") or []))
        blob = f"{rel.get('albumTitle') or ''} {notes_txt} {rel.get('category') or ''}".lower()
        if "remaster" in blob or "re-master" in blob:
            continue
        if rel.get("category") == "Podcast":
            continue
        miss = [t for t in rel.get("tracks", []) if not t.get("previewUrl") and not t.get("youtubeId")]
        if miss:
            missing_by_release[rel["id"]] = (rel, miss)

    total_targets = sum(len(v[1]) for v in missing_by_release.values())
    print(f"Deep-hunting {total_targets} non-ReMaster missing tracks across {len(missing_by_release)} releases...")

    found_itunes = 0
    found_yt = 0
    found_any = 0

    for rid, (rel, tracks) in missing_by_release.items():
        artist = rel["artist"]
        album = rel.get("albumTitle") or ""
        print(f"\n[{rid}] {artist} — {album} ({len(tracks)} missing)")

        # 1. Try album-level iTunes lookup if multiple tracks or album title present
        alb_itunes_tracks = []
        if len(tracks) >= 2 and album:
            alb_itunes_tracks = hunt_itunes_album_tracks(artist, album)
            if alb_itunes_tracks:
                print(f"  -> Found iTunes album with {len(alb_itunes_tracks)} tracks!")

        for t in tracks:
            title = t["title"]
            disp = t.get("displayText") or ""
            ckey = f"track::{E.norm_str(artist)}::{E.norm_str(title)}::{E.norm_str(album)}"
            entry = dict(cache.get(ckey) or {"itunes": None, "youtube": None})

            it = entry.get("itunes")
            yt = entry.get("youtube")

            # Match against album-level iTunes tracks first
            if not (it and it.get("previewUrl")) and alb_itunes_tracks:
                tvs = title_variants(title)
                for item in alb_itunes_tracks:
                    if item.get("previewUrl") and relaxed_title_match(tvs, item.get("trackName") or ""):
                        art = (item.get("artworkUrl100") or "").replace("100x100bb", "600x600bb") or None
                        it = {
                            "previewUrl": item["previewUrl"],
                            "appleMusicUrl": item.get("trackViewUrl"),
                            "itunesTrackName": item.get("trackName"),
                            "itunesArtistName": item.get("artistName"),
                            "itunesArtwork": art,
                        }
                        break

            # Single-track iTunes search
            if not (it and it.get("previewUrl")):
                it = hunt_itunes_single(artist, title, album, disp)

            # YouTube search
            if not (yt and yt.get("youtubeId")):
                yt = hunt_youtube(artist, title, album, disp)

            if it and it.get("previewUrl"):
                found_itunes += 1
            if yt and yt.get("youtubeId"):
                found_yt += 1
            if (it and it.get("previewUrl")) or (yt and yt.get("youtubeId")):
                found_any += 1
                entry["itunes"] = it
                entry["youtube"] = yt
                cache[ckey] = entry
                status_parts = []
                if it and it.get("previewUrl"):
                    status_parts.append(f"iTunes({it.get('itunesTrackName')})")
                if yt and yt.get("youtubeId"):
                    status_parts.append(f"YT({yt.get('youtubeId')}: {yt.get('youtubeTitle','')[:36]})")
                print(f"  + MATCHED {title}: " + " | ".join(status_parts))
            else:
                print(f"  - still unmatched: {title}")

    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== DEEP HUNT COMPLETE ===")
    print(f"Recovered: {found_any}/{total_targets} tracks (iTunes previews: {found_itunes}, YouTube embeds: {found_yt})")


if __name__ == "__main__":
    main()
