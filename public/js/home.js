/**
 * Homepage Controller (/) — 混音師康小白 Shiro Kou
 */

import {
  copyText,
  escHtml,
  loadSiteData,
  renderFooter,
  renderHeader,
} from "./common.js";
import { ICONS } from "./icons.js";
import { renderAlbumTileHtml, studioPlayer } from "./player.js";

const FEATURED_PRIORITY_ARTISTS = [
  "韋禮安",
  "陳建瑋",
  "A-Lin",
  "林宥嘉",
  "劉若英",
  "S.H.E",
  "蘇慧倫",
  "徐若瑄",
  "Ella 陳嘉樺",
  "理想混蛋",
  "彭佳慧",
  "魏如萱",
  "周興哲",
  "麋先生",
  "老王樂隊",
  "甜約翰",
  "柏霖",
  "熊美玲",
  "李千娜",
  "許茹芸",
  "丁噹",
];

function buildCarouselPages(releases, perPage = 18) {
  const ordered = [];
  const used = new Set();

  // Page 1 leads with flagship & awarded artists (1 per artist for rich immediate impact)
  const seenArtistsPage1 = new Set();
  for (const target of FEATURED_PRIORITY_ARTISTS) {
    const match = releases.find(
      (r) =>
        r.coverImage &&
        !used.has(r.id) &&
        (r.artist.includes(target) || target.includes(r.artist)) &&
        r.category === "唱片混音"
    );
    if (match && !seenArtistsPage1.has(match.artist)) {
      ordered.push(match);
      used.add(match.id);
      seenArtistsPage1.add(match.artist);
    }
    if (ordered.length >= perPage) break;
  }

  // Include 100% of ALL remaining releases (every album, Mastering, movie/game, songwriting, Podcast, VTuber!)
  const remaining = releases
    .filter((r) => !used.has(r.id))
    .sort((a, b) => Number(Boolean(b.coverImage)) - Number(Boolean(a.coverImage)) || a.order - b.order);

  for (const r of remaining) {
    ordered.push(r);
    used.add(r.id);
  }

  const pages = [];
  for (let i = 0; i < ordered.length; i += perPage) {
    pages.push(ordered.slice(i, i + perPage));
  }
  return pages;
}

async function initHome() {
  renderHeader("home");
  studioPlayer.init();

  // Inject original flat pro-audio SVG emblems & fine-art laurels
  document.querySelectorAll("[data-icon]").forEach((el) => {
    const k = el.getAttribute("data-icon");
    if (ICONS[k]) el.innerHTML = ICONS[k];
  });

  // Match English subtitle TRUE ink width precisely to Chinese H1 ink width using Range measurement
  const fitHeroTitleWidth = () => {
    const zh = document.getElementById("hero-title-zh");
    const en = document.getElementById("hero-title-en");
    if (!zh || !en) return;
    en.style.fontSize = "";
    const rZh = document.createRange();
    rZh.selectNodeContents(zh);
    const rEn = document.createRange();
    rEn.selectNodeContents(en);
    const zhRect = rZh.getBoundingClientRect();
    const enRect = rEn.getBoundingClientRect();
    // Subtract trailing letter-spacing of last CJK character so right ink edge aligns flush
    const zhLs = parseFloat(getComputedStyle(zh).letterSpacing) || 0;
    const enLs = parseFloat(getComputedStyle(en).letterSpacing) || 0;
    const targetInkW = zhRect.width - zhLs;
    const curInkW = enRect.width - enLs;
    if (targetInkW > 0 && curInkW > 0) {
      const curSize = parseFloat(getComputedStyle(en).fontSize);
      const nextSize = curSize * (targetInkW / curInkW);
      en.style.fontSize = `${nextSize.toFixed(2)}px`;
    }
  };
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(() => {
      requestAnimationFrame(fitHeroTitleWidth);
    });
  }
  fitHeroTitleWidth();
  window.addEventListener("resize", fitHeroTitleWidth);

  const data = await loadSiteData();
  const { entrance, credit, meta } = data;
  renderFooter(meta, { showHeroNote: true });

  // Hero Background (preserve custom SSL/PMC 6-2/Audeze LCD-5 studio portrait)
  const heroBg = document.getElementById("hero-bg-img");
  if (heroBg && !heroBg.getAttribute("src")) {
    heroBg.src = "/assets/brand/hero-studio-ssl.jpg";
  }

  // Bio Lines (100% verbatim from Notion Entrance page)
  const bioEl = document.getElementById("hero-bio");
  if (bioEl) {
    bioEl.innerHTML = entrance.bioLines
      .filter((line) => line !== "Shiro Kou the Mixing Engineer")
      .map((line, i) => {
        const hi = line.includes("1000+") || line.includes("10 億");
        return `<p class="${hi ? "highlight" : ""}">${escHtml(line)}</p>`;
      })
      .join("");
  }

  // Paginated 6x3 Album Cover Wall Carousel (ALL releases across exact required pages, auto-advances every 3 seconds)
  const pages = buildCarouselPages(credit.releases, 18);
  const trackEl = document.getElementById("wall-carousel-track");
  const dotsEl = document.getElementById("wall-dots");
  const viewportEl = document.getElementById("wall-carousel-viewport");
  const prevBtn = document.getElementById("wall-prev");
  const nextBtn = document.getElementById("wall-next");

  if (trackEl && dotsEl && pages.length) {
    trackEl.innerHTML = pages
      .map(
        (pageItems) => `
        <div class="wall-carousel-slide">
          <div class="album-grid featured-grid">
            ${pageItems.map(renderAlbumTileHtml).join("")}
          </div>
        </div>
      `
      )
      .join("");

    dotsEl.innerHTML = pages
      .map(
        (_, idx) => `
        <button
          class="wall-dot ${idx === 0 ? "active" : ""}"
          data-slide-idx="${idx}"
          role="tab"
          aria-selected="${idx === 0 ? "true" : "false"}"
          aria-label="第 ${idx + 1} / ${pages.length} 頁作品"
          title="第 ${idx + 1} / ${pages.length} 頁"
        ></button>
      `
      )
      .join("");

    let currentSlide = 0;
    let pausedByHover = false;
    let timerId = null;

    const goToSlide = (idx) => {
      currentSlide = ((idx % pages.length) + pages.length) % pages.length;
      trackEl.style.transform = `translateX(-${currentSlide * 100}%)`;
      dotsEl.querySelectorAll(".wall-dot").forEach((dot, i) => {
        const isAct = i === currentSlide;
        dot.classList.toggle("active", isAct);
        dot.setAttribute("aria-selected", isAct ? "true" : "false");
      });
    };

    const startAuto = () => {
      clearInterval(timerId);
      timerId = setInterval(() => {
        const modalOpen =
          document.getElementById("album-modal-backdrop")?.classList.contains("open") ||
          document.getElementById("mv-modal-backdrop")?.classList.contains("open");
        if (!pausedByHover && !modalOpen) {
          goToSlide(currentSlide + 1);
        }
      }, 3000);
    };

    dotsEl.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-slide-idx]");
      if (!btn) return;
      goToSlide(parseInt(btn.getAttribute("data-slide-idx"), 10));
      startAuto();
    });

    prevBtn?.addEventListener("click", () => {
      goToSlide(currentSlide - 1);
      startAuto();
    });

    nextBtn?.addEventListener("click", () => {
      goToSlide(currentSlide + 1);
      startAuto();
    });

    if (viewportEl) {
      viewportEl.addEventListener("mouseenter", () => {
        pausedByHover = true;
      });
      viewportEl.addEventListener("mouseleave", () => {
        pausedByHover = false;
      });
    }

    trackEl.addEventListener("click", (e) => {
      const tile = e.target.closest("[data-release-id]");
      if (!tile) return;
      const rel = credit.releases.find((r) => r.id === tile.getAttribute("data-release-id"));
      if (rel) studioPlayer.openAlbum(rel);
    });
    trackEl.addEventListener("keydown", (e) => {
      if (e.key !== "Enter" && e.key !== " ") return;
      const tile = e.target.closest("[data-release-id]");
      if (!tile) return;
      e.preventDefault();
      const rel = credit.releases.find((r) => r.id === tile.getAttribute("data-release-id"));
      if (rel) studioPlayer.openAlbum(rel);
    });

    startAuto();
  }

  // Featured Artists Cloud (ALL 228 artists expanded directly on load)
  const artistsCloud = document.getElementById("artists-cloud");
  if (artistsCloud) {
    artistsCloud.innerHTML =
      entrance.featuredArtists
        .map(
          (name) =>
            `<a class="artist-chip" href="/credit?q=${encodeURIComponent(name)}">${escHtml(name)}</a>`
        )
        .join("") +
      `<span class="artist-chip" style="border-style:dashed;color:var(--text-muted);">……and more</span>`;
  }

  // Other Info (100% lossless rendering of every item in entrance.otherInfoBlocks)
  const otherEl = document.getElementById("other-info-grid");
  if (otherEl) {
    const blocks = entrance.otherInfoBlocks || [];
    const linkImg = blocks.find(
      (b) => b.type === "image" && (b.image?.src || "").includes("16.43.52")
    );
    const ottImg = blocks.find(
      (b) => b.type === "image" && (b.image?.src || "").includes("OTT_Plus")
    );
    const ytBlocks = blocks.filter((b) => b.type === "video" && b.video?.src);
    // Dynamically pick up the latest bookmark / link under 林正老師 from Notion
    const linHeadingIdx = blocks.findIndex((b) => (b.text || "").includes("林正老師"));
    const linLinkBlock =
      linHeadingIdx >= 0
        ? blocks.slice(linHeadingIdx + 1, linHeadingIdx + 4).find((b) => b.bookmark?.href || b.href)
        : null;
    const linHref = linLinkBlock?.bookmark?.href || linLinkBlock?.href || "https://janlinmusic.com/#home";
    const linTitle =
      linLinkBlock?.bookmark?.title && linLinkBlock.bookmark.title !== linHref
        ? linLinkBlock.bookmark.title
        : "林正 Jan Lin｜音樂製作 / 配唱錄音 / Vocal Edit / 合聲編寫";

    otherEl.innerHTML = `
      <!-- 1. Credit 寫法 (Merged into one single clean copy block) -->
      <div class="resource-card">
        <h3><span class="tri">▶︎</span> Credit 寫法</h3>
        <div class="credit-copy-box">
          <div class="credit-copy-text">
            <strong>康小白</strong> / Shiro Kou<br />
            <strong>結尾妖精聲音工程</strong> / Ending Fairy Audio Engineering
          </div>
          <button class="copy-btn" data-copy="康小白 Shiro Kou&#10;結尾妖精聲音工程 Ending Fairy Audio Engineering">複製</button>
        </div>
        <p style="margin:0;font-size:13px;color:var(--text-muted);">
          （英文的部分不一定要上，配合專輯如果大家都有上英文再上即可）
        </p>
      </div>

      <!-- 2. OTT Plus Plugin -->
      <div class="resource-card">
        <h3><span class="tri">▶︎</span> 我做的 Plug-in — OTT Plus（改良型 Multiband OTT）</h3>
        <div style="display:flex;gap:18px;align-items:center;flex-wrap:wrap;">
          ${
            ottImg?.image?.localSrc
              ? `<img src="${escHtml(ottImg.image.localSrc)}" alt="OTT Plus Logo" style="width:96px;height:96px;border-radius:10px;border:1px solid var(--border-strong);object-fit:cover;" />`
              : ""
          }
          <div style="flex:1;min-width:200px;">
            <p style="margin:0 0 12px;font-size:14px;color:var(--text-secondary);">
              OTT Plus 是 Ending Fairy Audio Engineering 的雙向多頻段壓縮器。免費下載 macOS Apple Silicon VST3。
            </p>
            <a class="btn btn-outline" style="padding:9px 16px;font-size:12px;" href="https://ott-plus-ending-fairy.rationallyre128.chatgpt.site/" target="_blank" rel="noopener">
              前往下載 OTT Plus ↗
            </a>
          </div>
        </div>
      </div>

      <!-- 3. 音樂串流平台 Link 整合器 -->
      <div class="resource-card">
        <h3><span class="tri">▶︎</span> 音樂串流平台 Link 整合器</h3>
        <a class="bookmark-card" href="https://ashleykou.github.io/Music-Publishing-Links/" target="_blank" rel="noopener">
          <div>
            <div class="bookmark-title">音樂串流平台多合一連結</div>
            <div class="bookmark-url">https://ashleykou.github.io/Music-Publishing-Links/</div>
          </div>
          <span style="color:var(--gold);">↗</span>
        </a>
        ${
          linkImg?.image?.localSrc
            ? `<div style="font-size:12px;color:var(--text-muted);">（↓ 範例）</div>
               <div style="border-radius:6px;overflow:hidden;border:1px solid var(--border-subtle);">
                 <img src="${escHtml(linkImg.image.localSrc)}" alt="音樂串流平台 Link 整合器範例" loading="lazy" />
               </div>`
            : ""
        }
      </div>

      <!-- 4. 合作夥伴與實用指南 -->
      <div class="resource-card">
        <h3><span class="tri">▶︎</span> 合作夥伴與實用資源</h3>
        <div style="font-size:12px;color:var(--gold);letter-spacing:0.06em;margin-top:4px;">▶︎ 林正老師（人聲專門技師）</div>
        <a class="bookmark-card" href="${escHtml(linHref)}" target="_blank" rel="noopener">
          <div>
            <div class="bookmark-title">🎙️ ${escHtml(linTitle)}</div>
            <div class="bookmark-url">${escHtml(linHref)}</div>
          </div>
          <span style="color:var(--gold);">↗</span>
        </a>

        <div style="font-size:12px;color:var(--gold);letter-spacing:0.06em;margin-top:6px;">▶︎ 如何申請 ISRC Code</div>
        <a class="bookmark-card" href="https://share.gemini.google/Wbz8JSOlffDp" target="_blank" rel="noopener">
          <div>
            <div class="bookmark-title">如何申請 ISRC Code 完整教學</div>
            <div class="bookmark-url">https://share.gemini.google/Wbz8JSOlffDp</div>
          </div>
          <span style="color:var(--gold);">↗</span>
        </a>

        <div style="font-size:12px;color:var(--gold);letter-spacing:0.06em;margin-top:6px;">▶︎ 錄音器材歷史與技術筆記</div>
        <a class="bookmark-card" href="/gear">
          <div>
            <div class="bookmark-title">✍🏻 康小白錄音器材筆記</div>
            <div class="bookmark-desc">LA-2A、1176、SSL / Neve Console、NS-10、Pro Tools 等 8 篇經典筆記</div>
          </div>
          <span style="color:var(--gold);">前往 →</span>
        </a>
      </div>

      <!-- 5. YouTube 影音分享 1 -->
      <div class="resource-card">
        <h3><span class="tri">▶︎</span> 都市傳說 - 聽說某個 DAW 聲音比較好 🤔</h3>
        <p style="margin:0;font-size:13px;color:var(--text-muted);">
          Pro Tools / Logic Pro / LUNA / Reaper / MixBus32c / Cubase / Studio One
        </p>
        <div class="video-embed-box" style="margin:4px 0 0;">
          <iframe src="${escHtml(ytBlocks[0]?.video?.src || "https://www.youtube.com/embed/-S8e3IVOx2A?rel=0")}" title="都市傳說 - 聽說某個 DAW 聲音比較好" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
        </div>
      </div>

      <!-- 6. YouTube 影音分享 2 -->
      <div class="resource-card">
        <h3><span class="tri">▶︎</span> Pro Audio 如何正確的進行 AB Test？</h3>
        <p style="margin:0;font-size:13px;color:var(--text-muted);">
          正確音量匹配與盲測方式分享
        </p>
        <div class="video-embed-box" style="margin:4px 0 0;">
          <iframe src="${escHtml(ytBlocks[1]?.video?.src || "https://www.youtube.com/embed/JACwZBoyP_A?rel=0")}" title="Pro Audio 如何正確的進行 AB Test？" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
        </div>
      </div>
    `;

    otherEl.querySelectorAll("[data-copy]").forEach((btn) => {
      btn.addEventListener("click", () => {
        copyText(btn.getAttribute("data-copy"), "已複製 Credit 文字");
      });
    });
  }
}

initHome().catch(console.error);
