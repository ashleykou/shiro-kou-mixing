/**
 * Credit / Discography Page Controller (/credit)
 * Pure uninterrupted 322-release album cover wall + interactive modal player/MV
 * + Abbey Road 3-tier warm stone bands for Collaborating Artists & all 5 text archives.
 */

import {
  escHtml,
  loadSiteData,
  renderFooter,
  renderHeader,
  renderRichSegments,
} from "./common.js";
import { ICONS } from "./icons.js";
import { renderAlbumTileHtml, studioPlayer } from "./player.js";

const ARCHIVE_SECTIONS = [
  { key: "awards", id: "archive-awards", eyebrow: "AWARDS & RECOGNITION", title: "獲獎紀錄", isAward: true, band: "stone-band-1" },
  { key: "tvAds", id: "archive-tvads", eyebrow: "COMMERCIAL SCORING", title: "電視廣告配樂", isAward: false, band: "stone-band-2" },
  { key: "arrangement", id: "archive-arrangement", eyebrow: "ARRANGEMENT & PRODUCTION", title: "編曲／製作／Guitar Dubbin", isAward: false, band: "stone-band-3" },
  { key: "lectures", id: "archive-lectures", eyebrow: "TALKS & WORKSHOPS", title: "講座與訪談", isAward: false, band: "stone-band-1" },
  { key: "translation", id: "archive-translation", eyebrow: "TRANSLATION", title: "中日翻譯", isAward: false, band: "stone-band-2" },
];

async function initCredit() {
  renderHeader("credit");
  studioPlayer.init();

  const emblemEl = document.getElementById("credit-emblem");
  if (emblemEl) emblemEl.innerHTML = ICONS.credit;

  const data = await loadSiteData();
  const { credit, entrance, meta } = data;
  renderFooter(meta);

  const heroBg = document.getElementById("credit-hero-bg");
  if (heroBg && credit.coverImage) heroBg.src = credit.coverImage;

  const params = new URLSearchParams(window.location.search);
  const state = {
    query: (params.get("q") || "").trim(),
  };

  function matchesQuery(r, q) {
    if (!q) return true;
    const ql = q.toLowerCase();
    if ((r.artist || "").toLowerCase().includes(ql)) return true;
    if ((r.albumTitle || "").toLowerCase().includes(ql)) return true;
    if ((r.category || "").toLowerCase().includes(ql)) return true;
    if ((r.awards || []).some((a) => a.toLowerCase().includes(ql))) return true;
    if ((r.notes || []).some((n) => (n.text || "").toLowerCase().includes(ql))) return true;
    if (
      (r.tracks || []).some(
        (t) =>
          (t.title || "").toLowerCase().includes(ql) ||
          (t.displayText || "").toLowerCase().includes(ql) ||
          (t.artist || "").toLowerCase().includes(ql)
      )
    ) {
      return true;
    }
    return false;
  }

  const wallContainer = document.getElementById("credit-wall");
  const resultsMeta = document.getElementById("results-meta");

  function renderWall() {
    const filtered = credit.releases.filter((r) => matchesQuery(r, state.query));

    if (state.query) {
      resultsMeta.innerHTML = `
        <div class="active-filter-bar">
          <span>篩選歌手／關鍵字：<strong>${escHtml(state.query)}</strong>（${filtered.length} 張作品）</span>
          <button type="button" id="clear-artist-filter" aria-label="清除篩選">顯示全部 ✕</button>
        </div>
        <div style="font-size:12px;">點擊任意封面展開完整曲目試聽與 MV</div>
      `;
      document.getElementById("clear-artist-filter")?.addEventListener("click", () => {
        state.query = "";
        window.history.replaceState({}, "", "/credit");
        renderWall();
        renderArchives();
      });
    } else {
      resultsMeta.innerHTML = `
        <div>點擊任意封面展開完整曲目試聽與官方 MV</div>
      `;
    }

    if (!filtered.length) {
      wallContainer.innerHTML = `
        <div style="text-align:center;padding:64px 24px;border:1px dashed var(--border-on-stone);border-radius:var(--radius-md);color:var(--ink-on-stone-sub);">
          找不到符合「${escHtml(state.query)}」的專輯作品。
        </div>
      `;
      return;
    }

    wallContainer.innerHTML = `<div class="album-grid">${filtered
      .map(renderAlbumTileHtml)
      .join("")}</div>`;
  }

  wallContainer.addEventListener("click", (e) => {
    const tile = e.target.closest("[data-release-id]");
    if (tile) {
      const rel = credit.releases.find((r) => r.id === tile.getAttribute("data-release-id"));
      if (rel) studioPlayer.openAlbum(rel);
    }
  });

  wallContainer.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" && e.key !== " ") return;
    const tile = e.target.closest("[data-release-id]");
    if (!tile) return;
    e.preventDefault();
    const rel = credit.releases.find((r) => r.id === tile.getAttribute("data-release-id"));
    if (rel) studioPlayer.openAlbum(rel);
  });

  const archivesHost = document.getElementById("credit-archives");
  function renderArchives() {
    const q = state.query.toLowerCase();
    archivesHost.innerHTML = ARCHIVE_SECTIONS.map((sec) => {
      const items = (credit.textSections[sec.key] || []).filter((item) => {
        if (!q) return true;
        if (item.type === "video") return sec.key === "tvAds" && "犀牛盾".includes(q);
        return (item.text || "").toLowerCase().includes(q);
      });
      if (q && !items.length) return "";

      return `
        <section class="archive-section ${sec.band}" id="${sec.id}">
          <div class="container">
            <div class="section-header" style="margin-bottom:28px;">
              <div>
                <div class="section-eyebrow">${sec.eyebrow}</div>
                <h2 class="section-title" style="font-size:clamp(22px,2.8vw,32px);">【${sec.title}】</h2>
              </div>
              <span style="font-family:var(--font-mono);font-size:12px;opacity:0.75;">${items.length} 筆紀錄</span>
            </div>
            <div class="archive-grid" ${sec.key === "translation" || sec.key === "lectures" ? 'style="grid-template-columns:1fr;"' : ""}>
              ${items
                .map((item) => {
                  if (item.type === "video" && item.videoSrc) {
                    return `
                      <div class="archive-item" style="grid-column:1 / -1;">
                        <div class="video-embed-box" style="max-width:680px;margin:0;">
                          <iframe src="${escHtml(item.videoSrc)}" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
                        </div>
                      </div>
                    `;
                  }
                  return `<div class="archive-item ${sec.isAward ? "award-item" : ""}">${renderRichSegments(item.segments, item.text)}</div>`;
                })
                .join("")}
            </div>
          </div>
        </section>
      `;
    }).join("");
  }

  // Render Collaborating Artists band (bright hover-zooming artist chips)
  const creditArtistsEl = document.getElementById("credit-artists-cloud");
  if (creditArtistsEl) {
    const artistList = (credit.featuredArtists?.length ? credit.featuredArtists : entrance.featuredArtists) || [];
    creditArtistsEl.innerHTML =
      artistList
        .map(
          (name) =>
            `<button type="button" class="artist-chip" data-filter-artist="${escHtml(name)}">${escHtml(name)}</button>`
        )
        .join("") +
      `<span class="artist-chip" style="border-style:dashed;opacity:0.65;cursor:default;">……and more</span>`;

    creditArtistsEl.addEventListener("click", (e) => {
      const chip = e.target.closest("[data-filter-artist]");
      if (!chip) return;
      state.query = chip.getAttribute("data-filter-artist");
      renderWall();
      renderArchives();
      document.getElementById("credit-wall-section")?.scrollIntoView({ behavior: "smooth" });
    });
  }

  renderWall();
  renderArchives();
}

initCredit().catch(console.error);
