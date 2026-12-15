/**
 * Lossless Notion Rich Block Renderer for Mixing, Mastering & Subpages.
 * Supports full-width alternating Obsidian / Charcoal / Sterling Sound Gold bands.
 */

import { escHtml, renderRichSegments } from "./common.js";
import { ICONS } from "./icons.js";

const BANNER_META = {
  "/credit": {
    icon: "credit",
    title: "作品集 Credit",
    sub: "My Credit 工作經歷與影音試聽",
    arrow: "前往作品集 →",
  },
  "/mixing": {
    icon: "mixing",
    title: "找我混音 Mix With Me",
    sub: "混音合作流程與報價說明",
    arrow: "查看方案 →",
  },
  "/mastering": {
    icon: "mastering",
    title: "線上母帶 Online Mastering",
    sub: "線上母帶後期處理服務",
    arrow: "查看方案 →",
  },
};

export function renderNotionBlocks(blocks) {
  const parts = [];
  let bannerBuf = [];
  let artistBuf = [];
  let artistHasMore = false;

  const isArtistRosterLine = (txt) =>
    (txt.match(/\//g) || []).length >= 8 &&
    (txt.includes("A-Lin") || txt.includes("陳建瑋") || txt.includes("and more"));

  const flushArtists = () => {
    if (!artistBuf.length) return;
    parts.push(`
      <div class="artists-cloud" style="margin:6px 0 16px;">
        ${artistBuf
          .map(
            (name) =>
              `<a class="artist-chip" href="/credit?q=${encodeURIComponent(name)}">${escHtml(name)}</a>`
          )
          .join("")}
        ${
          artistHasMore
            ? `<span class="artist-chip" style="border-style:dashed;opacity:0.7;cursor:default;">……and more</span>`
            : ""
        }
      </div>
    `);
    artistBuf = [];
    artistHasMore = false;
  };

  const flushBanners = () => {
    if (!bannerBuf.length) return;
    // Filter out Spotify links (removed per design direction)
    const valid = bannerBuf.filter((b) => {
      const href = b.image?.linkHref || "";
      return Boolean(BANNER_META[href]);
    });
    if (valid.length) {
      parts.push(`
        <div class="notion-banners-row">
          ${valid
            .map((b) => {
              const href = b.image.linkHref;
              const meta = BANNER_META[href];
              return `
                <a class="service-card" style="padding:22px 24px;gap:14px;" href="${escHtml(href)}">
                  <div>
                    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:14px;">
                      <span class="service-emblem">${ICONS[meta.icon] || ""}</span>
                      <span class="service-num">${escHtml(meta.icon.toUpperCase())}</span>
                    </div>
                    <div class="service-title" style="font-size:18px;margin:0 0 4px;">${escHtml(meta.title)}</div>
                    <div class="service-desc" style="font-size:12.5px;">${escHtml(meta.sub)}</div>
                  </div>
                  <span class="service-arrow">${escHtml(meta.arrow)}</span>
                </a>
              `;
            })
            .join("")}
        </div>
      `);
    }
    bannerBuf = [];
  };

  for (const b of blocks || []) {
    const t = b.type;
    const txt = (b.text || "").trim();

    if (t === "text" && txt && isArtistRosterLine(txt)) {
      flushBanners();
      if (txt.includes("and more")) artistHasMore = true;
      const cleaned = txt.replace(/……and more/g, "").replace(/\.\.\.and more/g, "");
      cleaned
        .split("/")
        .map((s) => s.trim())
        .filter(Boolean)
        .forEach((n) => artistBuf.push(n));
      continue;
    } else if (t !== "text" || txt) {
      flushArtists();
    }

    if (t === "image" && b.image?.linkHref) {
      bannerBuf.push(b);
      continue;
    } else {
      flushBanners();
    }

    if (t === "divider") {
      continue;
    }

    if (t === "header") {
      parts.push(`<h2 class="notion-h1" style="margin-top:0;">${renderRichSegments(b.segments, txt)}</h2>`);
      continue;
    }

    if (t === "sub_header") {
      parts.push(`<h3 class="notion-h2">${renderRichSegments(b.segments, txt)}</h3>`);
      continue;
    }

    if (t === "sub_sub_header" || t === "header_4") {
      parts.push(`<h4 class="notion-h3">${renderRichSegments(b.segments, txt)}</h4>`);
      continue;
    }

    if (t === "text") {
      if (!txt) continue;
      const isWarn = txt.startsWith("⚠️");
      parts.push(
        `<p class="notion-p ${isWarn ? "callout-warn" : ""}">${renderRichSegments(b.segments, txt)}</p>`
      );
      continue;
    }

    if (t === "bulleted_list" || t === "numbered_list") {
      parts.push(`<p class="notion-p">• ${renderRichSegments(b.segments, txt)}</p>`);
      continue;
    }

    if (t === "table") {
      const rows = (b.children || [])
        .map((row) => {
          const cells = (row.cells || [])
            .map((c) => `<td>${renderRichSegments(c.segments, c.text)}</td>`)
            .join("");
          return `<tr>${cells}</tr>`;
        })
        .join("");
      parts.push(`<div class="notion-table-wrap"><table class="notion-table"><tbody>${rows}</tbody></table></div>`);
      continue;
    }

    if (t === "image" && b.image) {
      const src = b.image.localSrc || b.image.src;
      if (src) {
        parts.push(`<div class="notion-image-card"><img src="${escHtml(src)}" alt="${escHtml(b.image.caption || "")}" loading="lazy" /></div>`);
      }
      continue;
    }

    if (t === "bookmark" && b.bookmark) {
      const bm = b.bookmark;
      parts.push(`
        <a class="bookmark-card" href="${escHtml(bm.href)}" target="_blank" rel="noopener">
          <div>
            <div class="bookmark-title">${escHtml(bm.title || bm.href)}</div>
            ${bm.description ? `<div class="bookmark-desc">${escHtml(bm.description)}</div>` : ""}
            <div class="bookmark-url">${escHtml(bm.href)}</div>
          </div>
          <span style="color:var(--gold);font-size:16px;">↗</span>
        </a>
      `);
      continue;
    }

    if (t === "video" && b.video?.src) {
      parts.push(
        `<div class="video-embed-box"><iframe src="${escHtml(b.video.src)}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>`
      );
      continue;
    }

    if ((t === "alias" || t === "page") && (b.href || txt)) {
      const href = b.href || "#";
      const ext = href.startsWith("http") ? `target="_blank" rel="noopener"` : "";
      parts.push(`
        <a class="bookmark-card" href="${escHtml(href)}" ${ext}>
          <div class="bookmark-title">${escHtml(txt)}</div>
          <span style="color:var(--gold);font-size:14px;">前往 →</span>
        </a>
      `);
      continue;
    }
  }

  flushArtists();
  flushBanners();
  return parts.join("");
}

/**
 * Split a Notion page's blocks at every top-level `header` block into distinct
 * full-width Abbey Road 3-tier warm stone depth bands:
 *   Tier 1 (#EAE5DD) -> Tier 2 (#D3CDC3) -> Tier 3 (#B8AFA1) -> repeat
 */
export function renderNotionBands(blocks) {
  const sections = [];
  let current = { heading: "", blocks: [] };

  for (const b of blocks || []) {
    if (b.type === "divider") continue;
    if (b.type === "text" && !(b.text || "").trim()) continue;

    if (b.type === "header") {
      if (current.blocks.length) sections.push(current);
      current = { heading: (b.text || "").trim(), blocks: [b] };
    } else {
      current.blocks.push(b);
    }
  }
  if (current.blocks.length) sections.push(current);

  const stoneTiers = ["stone-band-1", "stone-band-2", "stone-band-3"];
  let tierIdx = 0;

  return sections
    .map((sec) => {
      const html = renderNotionBlocks(sec.blocks);
      if (!html.trim()) return "";
      const tone = stoneTiers[tierIdx % stoneTiers.length];
      tierIdx += 1;
      return `
        <section class="doc-band ${tone}">
          <div class="container-narrow">
            <div class="notion-doc">${html}</div>
          </div>
        </section>
      `;
    })
    .join("");
}
