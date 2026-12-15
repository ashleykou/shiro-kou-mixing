#!/usr/bin/env python3
"""
Parse extracted Notion JSON (or Notion API normalized output) into clean,
100% lossless structured data for the Shiro Kou Mixing Engineer website.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path("/Users/SONYpa/.gemini/antigravity/scratch/shiro-kou-mixing")
RAW_DIR = ROOT / "data" / "raw"
OUT_PATH = ROOT / "data" / "parsed-notion.json"

BANNER_HREF_OVERRIDES = {
    # entrance
    "1541afb6-8cbf-8097-8f2a-d4ce3130aa08": "/mixing",
    "1541afb6-8cbf-8090-864f-e489afff93e3": "/mastering",
    "1541afb6-8cbf-8054-90d7-cd73608bf42c": "/credit",
    "1541afb6-8cbf-80ed-8f4c-e52989530d6d": "https://pse.is/5ryca9",
    # mixing
    "1541afb6-8cbf-803b-b26a-ff484d9bbea8": "/credit",
    "1541afb6-8cbf-8058-bebc-f7272ffe21ee": "https://pse.is/5ryca9",
    "1551afb6-8cbf-8078-be8e-c803e4f188a3": "/mastering",
    # mastering
    "1541afb6-8cbf-806e-a019-ec88b0fee93c": "/credit",
    "1541afb6-8cbf-80ca-a435-d10c8e6cb8e2": "https://pse.is/5ryca9",
    "1551afb6-8cbf-804a-ae38-f88c49167c07": "/mixing",
}

INTERNAL_ROUTE_MAP = {
    "0f3dcee3f0494256baabe90fa39815e7": "/",
    "1c1ffd9b41fd4107aae2e7715b81dddc": "/credit",
    "a3987dc6b20f4400a57c10f1dc2886b5": "/mixing",
    "1271afb68cbf80a7b8c6ce8ea237f8f4": "/mastering",
    "51aeaa8ea0e14ff481816ec20eb6feb5": "/gear",
}


def extract_youtube_id(url: str | None) -> str | None:
    if not url:
        return None
    u = url.strip()
    if not u:
        return None
    # Match youtube.com/watch?v=, youtu.be/, youtube.com/embed/, youtube.com/shorts/
    parsed = urlparse(u)
    host = (parsed.netloc or "").lower()
    if "youtu.be" in host:
        vid = parsed.path.lstrip("/").split("/")[0]
        return vid if len(vid) >= 6 else None
    if "youtube.com" in host or "youtube-nocookie.com" in host:
        if parsed.path.startswith("/embed/"):
            vid = parsed.path.split("/embed/")[1].split("/")[0]
            return vid if len(vid) >= 6 else None
        if parsed.path.startswith("/shorts/"):
            vid = parsed.path.split("/shorts/")[1].split("/")[0]
            return vid if len(vid) >= 6 else None
        qs = parse_qs(parsed.query)
        if "v" in qs and qs["v"]:
            return qs["v"][0]
    return None


def is_broken_self_anchor(url: str | None) -> bool:
    if not url:
        return False
    return "sonysony.notion.site/p/Credit-" in url and "#" in url


def clean_internal_href(href: str | None) -> str | None:
    if not href:
        return None
    if is_broken_self_anchor(href):
        return None
    if href.rstrip("/") == "https://sonysony.notion.site":
        return "/mastering"
    for pid, route in INTERNAL_ROUTE_MAP.items():
        if pid in href.replace("-", ""):
            return route
    return href


def is_award_line(text: str) -> bool:
    keywords = [
        "金曲獎",
        "金馬獎",
        "金音獎",
        "金鐘獎",
        "hito",
        "Hito",
        "Freshmusic",
        "浪潮音樂",
        "中華音樂人交流協會",
        "十大單曲",
        "十大專輯",
        "年度歌曲",
        "最佳",
        "獲得第",
        "入圍第",
        "榮獲",
    ]
    return any(k in text for k in keywords)


def normalize_block_hrefs(blocks: list[dict]) -> list[dict]:
    out = []
    for b in blocks:
        nb = dict(b)
        bid = nb.get("id")
        if nb.get("href"):
            nb["href"] = clean_internal_href(nb["href"])
        if nb.get("image") and bid in BANNER_HREF_OVERRIDES:
            nb["image"] = dict(nb["image"])
            nb["image"]["linkHref"] = BANNER_HREF_OVERRIDES[bid]
        elif nb.get("image") and nb["image"].get("linkHref"):
            nb["image"] = dict(nb["image"])
            nb["image"]["linkHref"] = clean_internal_href(nb["image"]["linkHref"])
        if nb.get("segments"):
            new_segs = []
            for s in nb["segments"]:
                ns = dict(s)
                if ns.get("href"):
                    ns["href"] = clean_internal_href(ns["href"])
                new_segs.append(ns)
            nb["segments"] = new_segs
        if nb.get("children"):
            nb["children"] = normalize_block_hrefs(nb["children"])
        out.append(nb)
    return out


def extract_tracks_from_lines(
    lines: list[dict], default_artist: str, release_id: str
) -> tuple[str, list[dict], list[str], list[dict]]:
    """
    Given right-column text blocks, extract:
    - album_title
    - tracks list
    - awards list
    - notes list (extra non-track lines)
    """
    album_title = ""
    tracks = []
    awards = []
    notes = []

    # First pass: split multi-line text blocks into logical sub-lines while preserving links
    flat_lines = []
    for line in lines:
        txt = (line.get("text") or "").strip()
        if not txt:
            continue
        segs = line.get("segments") or []
        # Check if this text block contains multiple lines with separate tracks (e.g. \n《...》)
        if "\n" in txt:
            # Reconstruct per-line segments accurately
            cur_text = ""
            cur_segs = []
            for s in segs:
                parts = (s.get("text") or "").split("\n")
                for pi, part in enumerate(parts):
                    if pi > 0:
                        if cur_text.strip():
                            flat_lines.append({"text": cur_text.strip(), "segments": cur_segs})
                        cur_text = ""
                        cur_segs = []
                    if part:
                        cur_text += part
                        ns = dict(s)
                        ns["text"] = part
                        cur_segs.append(ns)
            if cur_text.strip():
                flat_lines.append({"text": cur_text.strip(), "segments": cur_segs})
            elif not segs:
                for p in txt.split("\n"):
                    if p.strip():
                        flat_lines.append({"text": p.strip(), "segments": []})
        else:
            flat_lines.append({"text": txt, "segments": segs})

    track_idx = 0
    for idx, fl in enumerate(flat_lines):
        txt = fl["text"]
        segs = fl["segments"]

        # Collect first non-broken href in segments
        hrefs = [
            s["href"]
            for s in segs
            if s.get("href") and not is_broken_self_anchor(s["href"])
        ]
        primary_href = hrefs[0] if hrefs else None
        yt_id = extract_youtube_id(primary_href)

        # Check if line has song brackets 《...》 (ignore 《drama/movie》 nested inside parenthetical OST notes)
        txt_outside_ost_parens = re.sub(r"[（(][^）)]*《[^》]+》[^）)]*[）)]", "", txt)
        song_matches = re.findall(r"《([^》]+)》", txt_outside_ost_parens)

        # Detect album header line like 【30出頭】專輯... or 《專輯名》專輯
        is_album_header = (
            idx == 0
            and (
                txt.startswith("【")
                or "專輯" in txt
                or "EP" in txt.upper()
                or "迷你專輯" in txt
                or "LIVE RECORDING" in txt.upper()
                or "原聲帶" in txt
                or "合輯" in txt
            )
            and not (len(song_matches) == 1 and not txt.startswith("【") and "專輯" not in txt)
        )

        if is_album_header:
            # Extract clean album title
            m_alb = re.search(r"【([^】]+)】", txt)
            if m_alb:
                album_title = m_alb.group(1).strip()
            else:
                album_title = re.sub(r"[：:]\s*$", "", txt).strip()
            if is_award_line(txt):
                # Extract parenthetical award text if present, else whole line
                m_par = re.findall(r"[（(]([^）)]+)[）)]", txt)
                award_parts = [p for p in m_par if is_award_line(p)]
                awards.extend(award_parts if award_parts else [txt])
            notes.append({"text": txt, "segments": segs})
            # Edge case: album header ALSO contains a song 《...》 and has no other track lines
            if song_matches and not any("《" in x["text"] for x in flat_lines[idx + 1 :]):
                for sm in song_matches:
                    track_idx += 1
                    tracks.append(
                        {
                            "id": f"{release_id}-t{track_idx}",
                            "title": sm.strip(),
                            "displayText": txt,
                            "artist": default_artist,
                            "notionHref": primary_href,
                            "youtubeId": yt_id,
                            "youtubeUrl": f"https://www.youtube.com/watch?v={yt_id}" if yt_id else None,
                            "previewUrl": None,
                            "appleMusicUrl": None,
                            "matchSource": "notion" if yt_id else "none",
                        }
                    )
            continue

        # Check if line is purely an award line (no 《...》 song title, or starts with 入圍/獲得/榮獲/20xx)
        if is_award_line(txt) and not song_matches:
            awards.append(txt)
            notes.append({"text": txt, "segments": segs})
            continue
        if is_award_line(txt) and re.match(r"^(入圍|獲得|榮獲|提名|\d{4}\s)", txt):
            awards.append(txt)
            notes.append({"text": txt, "segments": segs})
            continue

        # If line contains 《song》
        if song_matches:
            # Check if there are multiple distinct 《song》 links in the same line
            if len(song_matches) > 1:
                # Try matching each 《song》 to its segment href
                for sm in song_matches:
                    seg_href = None
                    for s in segs:
                        if sm in (s.get("text") or "") and s.get("href") and not is_broken_self_anchor(s["href"]):
                            seg_href = s["href"]
                            break
                    seg_yt = extract_youtube_id(seg_href)
                    track_idx += 1
                    tracks.append(
                        {
                            "id": f"{release_id}-t{track_idx}",
                            "title": sm.strip(),
                            "displayText": txt if len(song_matches) == 1 else f"《{sm.strip()}》",
                            "artist": default_artist,
                            "notionHref": seg_href,
                            "youtubeId": seg_yt,
                            "youtubeUrl": f"https://www.youtube.com/watch?v={seg_yt}" if seg_yt else None,
                            "previewUrl": None,
                            "appleMusicUrl": None,
                            "matchSource": "notion" if seg_yt else "none",
                        }
                    )
            else:
                song_title = song_matches[0].strip()
                # Check if line starts with a specific artist name before 《 (e.g. 王凱琪《不完美最美》)
                track_artist = default_artist
                prefix = txt.split("《", 1)[0].lstrip("●•・- ").strip()
                if (
                    prefix
                    and len(prefix) <= 30
                    and not any(
                        w in prefix
                        for w in [
                            "日文版",
                            "韓文版",
                            "英文版",
                            "中文版",
                            "台語版",
                            "電影",
                            "電視",
                            "戲劇",
                            "插曲",
                            "片頭",
                            "片尾",
                            "主題曲",
                            "Podcast",
                            "手遊",
                            "臺灣吧",
                            "單曲",
                            "作詞",
                            "作曲",
                            "混音",
                            "Mastering",
                            "全曲目",
                            "（",
                            "(",
                        ]
                    )
                ):
                    track_artist = prefix
                track_idx += 1
                tracks.append(
                    {
                        "id": f"{release_id}-t{track_idx}",
                        "title": song_title,
                        "displayText": txt,
                        "artist": track_artist,
                        "notionHref": primary_href,
                        "youtubeId": yt_id,
                        "youtubeUrl": f"https://www.youtube.com/watch?v={yt_id}" if yt_id else None,
                        "previewUrl": None,
                        "appleMusicUrl": None,
                        "matchSource": "notion" if yt_id else "none",
                    }
                )
            if is_award_line(txt):
                m_par = re.findall(r"[（(]([^）)]+)[）)]", txt)
                award_parts = [p for p in m_par if is_award_line(p)]
                awards.extend(award_parts)
            continue

        # No 《...》: could be a note, role description, or an unbracketed song title (e.g. English title or plain title with YT link)
        if yt_id or (idx == 0 and len(flat_lines) == 1):
            # Treat as a track if it's a YouTube-linked song or standalone title in music categories
            if yt_id:
                track_idx += 1
                tracks.append(
                    {
                        "id": f"{release_id}-t{track_idx}",
                        "title": txt,
                        "displayText": txt,
                        "artist": default_artist,
                        "notionHref": primary_href,
                        "youtubeId": yt_id,
                        "youtubeUrl": f"https://www.youtube.com/watch?v={yt_id}",
                        "previewUrl": None,
                        "appleMusicUrl": None,
                        "matchSource": "notion",
                    }
                )
            else:
                notes.append({"text": txt, "segments": segs})
        else:
            notes.append({"text": txt, "segments": segs})

    # Derive fallback album_title if empty
    if not album_title:
        if tracks:
            album_title = tracks[0]["title"]
        elif notes:
            album_title = notes[0]["text"][:60]
        else:
            album_title = default_artist

    return album_title, tracks, awards, notes


def parse_credit(credit_raw: dict) -> dict:
    blocks = credit_raw["blocks"]
    cur_cat = None
    cur_artist = None

    category_map = {
        "【唱片混音】": "唱片混音",
        "【唱片 Mastering】": "唱片 Mastering",
        "【電影、遊戲、短片、長片混音 / Mastering】": "電影・遊戲・影視",
        "【作詞／作曲】": "作詞／作曲",
        "【VTuber】": "VTuber",
        "【Podcast】": "Podcast",
    }

    text_cat_map = {
        "【電視廣告配樂】": "tvAds",
        "【編曲／製作／Guitar Dubbin】": "arrangement",
        "【獲獎紀錄】": "awards",
        "【講座】": "lectures",
        "【中日翻譯】": "translation",
    }

    featured_artists_lines = []
    top_banners = []
    releases = []
    text_sections = {k: [] for k in text_cat_map.values()}
    skipped_unknown_blocks = []

    release_counter = 0

    def add_release(
        raw_cat: str,
        artist: str,
        cover_url: str | None,
        video_url: str | None,
        right_blocks: list[dict],
        block_id: str,
    ):
        nonlocal release_counter
        release_counter += 1
        rel_id = f"rel-{release_counter:03d}"
        cat_label = category_map.get(raw_cat, raw_cat.strip("【】"))
        album_title, tracks, awards, notes = extract_tracks_from_lines(
            right_blocks, artist, rel_id
        )
        # If left column was a YouTube video embed and first track has no youtubeId, attach it!
        vid_yt = extract_youtube_id(video_url)
        if vid_yt and tracks:
            if not tracks[0].get("youtubeId"):
                tracks[0]["youtubeId"] = vid_yt
                tracks[0]["youtubeUrl"] = f"https://www.youtube.com/watch?v={vid_yt}"
                tracks[0]["matchSource"] = "notion"
        elif vid_yt and not tracks:
            tracks.append(
                {
                    "id": f"{rel_id}-t1",
                    "title": album_title,
                    "displayText": album_title,
                    "artist": artist,
                    "notionHref": video_url,
                    "youtubeId": vid_yt,
                    "youtubeUrl": f"https://www.youtube.com/watch?v={vid_yt}",
                    "previewUrl": None,
                    "appleMusicUrl": None,
                    "matchSource": "notion",
                }
            )

        releases.append(
            {
                "id": rel_id,
                "blockId": block_id,
                "order": release_counter,
                "category": cat_label,
                "rawCategory": raw_cat,
                "artist": artist,
                "albumTitle": album_title,
                "coverOriginalUrl": cover_url,
                "coverImage": None,  # populated after download
                "videoEmbedUrl": video_url,
                "videoYoutubeId": vid_yt,
                "awards": awards,
                "isAwarded": len(awards) > 0,
                "notes": notes,
                "rawLines": [
                    {
                        "text": (rb.get("text") or "").strip(),
                        "segments": rb.get("segments") or [],
                    }
                    for rb in right_blocks
                    if (rb.get("text") or "").strip()
                ],
                "tracks": tracks,
            }
        )

    i = 0
    while i < len(blocks):
        b = blocks[i]
        t = b.get("type")
        txt = (b.get("text") or "").strip()

        if t == "header":
            cur_cat = txt
            cur_artist = None
            i += 1
            continue

        if cur_cat == "找我合作":
            if t == "image" and b.get("image"):
                img = dict(b["image"])
                img["linkHref"] = clean_internal_href(img.get("linkHref"))
                top_banners.append({"id": b["id"], "image": img})
            i += 1
            continue

        if cur_cat == "合作歌手":
            if t == "text" and txt:
                featured_artists_lines.append(txt)
            i += 1
            continue

        # Visual / discography categories
        if cur_cat in category_map:
            if t == "sub_header":
                cur_artist = txt
                i += 1
                continue

            if t == "column_list":
                cols = b.get("children") or []
                col0 = cols[0].get("children", []) if len(cols) > 0 else []
                col1 = cols[1].get("children", []) if len(cols) > 1 else []

                # Check corrupted Notion unknown blocks (2nd 徹摩)
                if all(c.get("type") == "unknown" for c in col0 + col1):
                    skipped_unknown_blocks.append(
                        {"blockId": b["id"], "artist": cur_artist, "category": cur_cat}
                    )
                    i += 1
                    continue

                # Special case: col0 has a sub_header (e.g. 歐開合唱團) and no image
                artist_name = cur_artist or ""
                trailing_next_artist = None
                cover_url = None
                video_url = None
                extra_left_texts = []

                for c in col0:
                    ct = c.get("type")
                    if ct == "image" and c.get("image") and c["image"].get("src"):
                        cover_url = c["image"]["src"]
                    elif ct == "video" and c.get("video") and c["video"].get("src"):
                        video_url = c["video"]["src"]
                    elif ct == "sub_header" and (c.get("text") or "").strip():
                        if cover_url or video_url:
                            trailing_next_artist = c["text"].strip()
                        else:
                            artist_name = c["text"].strip()
                    elif ct == "text" and (c.get("text") or "").strip():
                        extra_left_texts.append(c)

                right_blocks = [c for c in col1 if c.get("type") != "unknown"]

                # For 電影/遊戲 and Podcast (no sub_header), derive artist/project label
                if not artist_name:
                    first_txt = next(
                        ((c.get("text") or "").strip() for c in right_blocks if (c.get("text") or "").strip()),
                        "",
                    )
                    if cur_cat == "【電影、遊戲、短片、長片混音 / Mastering】":
                        m = re.search(r"《([^》]+)》", first_txt)
                        artist_name = m.group(1) if m else first_txt[:24]
                    elif cur_cat == "【Podcast】":
                        m = re.search(r"《([^》]+)》", first_txt)
                        artist_name = m.group(1) if m else "Podcast"
                    else:
                        artist_name = first_txt[:24] or "其他作品"

                add_release(
                    cur_cat,
                    artist_name,
                    cover_url,
                    video_url,
                    extra_left_texts + right_blocks,
                    b["id"],
                )
                if trailing_next_artist:
                    cur_artist = trailing_next_artist
                i += 1
                continue

            # VTuber section: bookmark + text
            if cur_cat == "【VTuber】":
                if t == "bookmark":
                    bm = b.get("bookmark") or {}
                    vt_artist = bm.get("title") or "Asche アッシュ"
                    vt_href = bm.get("href")
                    vt_lines = []
                    if vt_href:
                        vt_lines.append(
                            {
                                "text": f"{vt_artist} 官方頻道",
                                "segments": [{"text": f"{vt_artist} 官方頻道", "href": vt_href}],
                            }
                        )
                    # Collect following text blocks in VTuber
                    j = i + 1
                    while j < len(blocks) and blocks[j].get("type") != "header":
                        if (blocks[j].get("text") or "").strip():
                            vt_lines.append(blocks[j])
                        j += 1
                    add_release(cur_cat, vt_artist, None, None, vt_lines, b["id"])
                    i = j
                    continue
                i += 1
                continue

            # Stray text singles under 【唱片混音】 (e.g. ●許仁杰《...》, ●【夢想強音合輯 6】 + 3 lines)
            if t == "text" and txt:
                if txt.startswith("●【夢想強音合輯"):
                    group_blocks = [b]
                    j = i + 1
                    while j < len(blocks):
                        nb = blocks[j]
                        ntxt = (nb.get("text") or "").strip()
                        if nb.get("type") == "text" and ntxt and not ntxt.startswith("●"):
                            group_blocks.append(nb)
                            j += 1
                        else:
                            break
                    add_release(cur_cat, "夢想強音合輯 6", None, None, group_blocks, b["id"])
                    i = j
                    continue

                # Normal single bullet line like ●許仁杰《別讓愛情沈睡了》...
                clean_line = txt.lstrip("●•・ ").strip()
                artist_guess = clean_line.split("《", 1)[0].strip() if "《" in clean_line else cur_artist or "單曲作品"
                add_release(cur_cat, artist_guess, None, None, [b], b["id"])
                i += 1
                continue

            i += 1
            continue

        # Text-only categories (tvAds, arrangement, awards, lectures, translation)
        if cur_cat in text_cat_map:
            key = text_cat_map[cur_cat]
            if t == "text" and txt:
                segs = [
                    dict(s, href=clean_internal_href(s.get("href")))
                    for s in (b.get("segments") or [])
                ]
                while segs and not (segs[0].get("text") or "").lstrip("\r\n "):
                    segs.pop(0)
                if segs:
                    segs[0]["text"] = (segs[0].get("text") or "").lstrip("\r\n")
                while segs and not (segs[-1].get("text") or "").rstrip("\r\n "):
                    segs.pop()
                if segs:
                    segs[-1]["text"] = (segs[-1].get("text") or "").rstrip("\r\n")
                text_sections[key].append(
                    {
                        "id": b["id"],
                        "type": "text",
                        "text": txt,
                        "segments": segs,
                    }
                )
            elif t == "video" and b.get("video"):
                src = b["video"].get("src")
                text_sections[key].append(
                    {
                        "id": b["id"],
                        "type": "video",
                        "videoSrc": src,
                        "youtubeId": extract_youtube_id(src),
                        "caption": b["video"].get("caption") or "",
                    }
                )
            elif t == "bookmark" and b.get("bookmark"):
                text_sections[key].append(
                    {
                        "id": b["id"],
                        "type": "bookmark",
                        "bookmark": b["bookmark"],
                    }
                )
            i += 1
            continue

        i += 1

    # Parse featured artists array
    artists_list = []
    for line in featured_artists_lines:
        clean = re.sub(r"（詳列如下\s*↓）", "", line).replace("……and more", "")
        for part in clean.split("/"):
            p = part.strip()
            if p:
                artists_list.append(p)

    return {
        "title": credit_raw.get("title"),
        "icon": credit_raw.get("icon"),
        "coverOriginalUrl": credit_raw.get("coverImage"),
        "coverImage": None,
        "topBanners": top_banners,
        "featuredArtists": artists_list,
        "featuredArtistsRaw": featured_artists_lines,
        "releases": releases,
        "textSections": text_sections,
        "skippedUnknownBlocks": skipped_unknown_blocks,
    }


def main():
    with open(RAW_DIR / "step_79.json") as f:
        s79 = json.load(f)["value"]["pages"]
    with open(RAW_DIR / "step_46.json") as f:
        credit_raw = json.load(f)["value"]["credit"]

    entrance_raw = s79["entrance"]
    mixing_raw = s79["mixing"]
    mastering_raw = s79["mastering"]
    gear_raw = s79["gear"]

    credit = parse_credit(credit_raw)

    # Normalize blocks for entrance, mixing, mastering, gear
    entrance_blocks = normalize_block_hrefs(entrance_raw["blocks"])
    mixing_blocks = normalize_block_hrefs(mixing_raw["blocks"])
    mastering_blocks = normalize_block_hrefs(mastering_raw["blocks"])
    gear_blocks = normalize_block_hrefs(gear_raw["blocks"])

    # Extract clean entrance sections
    bio_lines = []
    hire_banners = []
    entrance_artists_raw = []
    other_info_blocks = []
    sec = "bio"
    for b in entrance_blocks:
        t = b.get("type")
        txt = (b.get("text") or "").strip()
        if t == "header" and "Hire Me" in txt:
            sec = "hire"
            continue
        elif t == "header" and "合作歌手" in txt:
            sec = "artists"
            continue
        elif t == "header" and "其他資訊" in txt:
            sec = "other"
            continue
        elif t == "divider":
            continue

        if sec == "bio" and t == "text" and txt:
            bio_lines.append(txt)
        elif sec == "hire" and t == "image" and b.get("image"):
            hire_banners.append({"id": b["id"], "image": b["image"]})
        elif sec == "artists" and t == "text" and txt:
            entrance_artists_raw.append(txt)
        elif sec == "other":
            other_info_blocks.append(b)

    entrance_artists = []
    for line in entrance_artists_raw:
        clean = line.replace("……and more", "")
        for part in clean.split("/"):
            p = part.strip()
            if p:
                entrance_artists.append(p)

    data = {
        "meta": {
            "siteName": "康小白 SHIRO KOU",
            "brandEn": "Ending Fairy Audio Engineering",
            "brandZh": "結尾妖精聲音工程",
            "email": "ashleykou@gmail.com",
            "spotifyUrl": "https://pse.is/5ryca9",
            "lastSyncedAt": datetime.now(timezone.utc).isoformat(),
            "notionPageIds": {
                "entrance": entrance_raw.get("pageId"),
                "credit": credit_raw.get("pageId"),
                "mixing": mixing_raw.get("pageId"),
                "mastering": mastering_raw.get("pageId"),
                "gear": gear_raw.get("pageId"),
            },
        },
        "entrance": {
            "title": entrance_raw.get("title"),
            "coverOriginalUrl": entrance_raw.get("coverImage"),
            "coverImage": None,
            "bioLines": bio_lines,
            "hireBanners": hire_banners,
            "featuredArtists": entrance_artists,
            "otherInfoBlocks": other_info_blocks,
        },
        "credit": credit,
        "mixing": {
            "title": mixing_raw.get("title"),
            "icon": mixing_raw.get("icon"),
            "coverOriginalUrl": mixing_raw.get("coverImage"),
            "coverImage": None,
            "blocks": mixing_blocks,
        },
        "mastering": {
            "title": mastering_raw.get("title"),
            "icon": mastering_raw.get("icon"),
            "coverOriginalUrl": mastering_raw.get("coverImage"),
            "coverImage": None,
            "blocks": mastering_blocks,
        },
        "gear": {
            "title": gear_raw.get("title"),
            "icon": gear_raw.get("icon"),
            "coverOriginalUrl": gear_raw.get("coverImage"),
            "coverImage": None,
            "articles": [
                {
                    "id": b["id"],
                    "title": (b.get("text") or "").strip(),
                    "url": b.get("href"),
                }
                for b in gear_blocks
                if b.get("type") == "page" and (b.get("text") or "").strip()
            ],
        },
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # Print detailed verification summary
    rels = credit["releases"]
    total_tracks = sum(len(r["tracks"]) for r in rels)
    yt_tracks = sum(1 for r in rels for t in r["tracks"] if t.get("youtubeId"))
    cat_counts = {}
    for r in rels:
        cat_counts[r["category"]] = cat_counts.get(r["category"], 0) + 1
    with_cover = sum(1 for r in rels if r.get("coverOriginalUrl"))
    awarded = sum(1 for r in rels if r.get("isAwarded"))

    print("=== PARSED NOTION VERIFICATION ===")
    print(f"Total releases: {len(rels)} (with cover: {with_cover}, awarded: {awarded})")
    print(f"Category breakdown: {cat_counts}")
    print(f"Total tracks extracted: {total_tracks} (already with YouTube ID: {yt_tracks})")
    print(f"Text sections: " + ", ".join(f"{k}={len(v)}" for k, v in credit["textSections"].items()))
    print(f"Entrance bio lines: {len(bio_lines)}, artists: {len(entrance_artists)}, other blocks: {len(other_info_blocks)}")
    print(f"Mixing blocks: {len(mixing_blocks)}, Mastering blocks: {len(mastering_blocks)}, Gear articles: {len(data['gear']['articles'])}")
    print(f"Skipped corrupted Notion blocks: {credit['skippedUnknownBlocks']}")


if __name__ == "__main__":
    main()
