/**
 * Subpage Controller for /mixing, /mastering, and /gear
 */

import {
  copyText,
  escHtml,
  loadSiteData,
  renderFooter,
  renderHeader,
} from "./common.js";
import { ICONS } from "./icons.js";
import { renderNotionBands } from "./notion-renderer.js";

async function initSubpage() {
  const pageKey = document.body.getAttribute("data-page");
  renderHeader(pageKey);

  // Inject bespoke flat pro-audio emblem if present
  const emblemEl = document.getElementById("subpage-emblem");
  if (emblemEl && ICONS[pageKey]) {
    emblemEl.innerHTML = ICONS[pageKey];
  }

  const data = await loadSiteData();
  renderFooter(data.meta);

  const page = data[pageKey];
  if (!page) return;

  const bg = document.getElementById("subpage-hero-bg");
  if (bg && page.coverImage) bg.src = page.coverImage;

  const titleEl = document.getElementById("subpage-title");
  if (titleEl && page.title) {
    titleEl.textContent = page.title;
  }

  const contentEl = document.getElementById("subpage-content");
  if (!contentEl) return;

  if (pageKey === "gear") {
    contentEl.innerHTML = `
      <section class="doc-band stone-band-2">
        <div class="container-narrow">
          <div class="gear-grid">
            ${(page.articles || [])
              .map(
                (art, idx) => `
                <a class="gear-card" href="${escHtml(art.url)}" target="_blank" rel="noopener">
                  <div>
                    <div class="gear-idx">NOTE ${String(idx + 1).padStart(2, "0")}</div>
                    <div class="gear-title">${escHtml(art.title)}</div>
                  </div>
                  <span class="gear-ext">閱讀全文 ↗</span>
                </a>
              `
              )
              .join("")}
          </div>
        </div>
      </section>
    `;
  } else {
    contentEl.innerHTML = renderNotionBands(page.blocks);
  }

  const copyEmailBtn = document.getElementById("copy-email-btn");
  if (copyEmailBtn) {
    copyEmailBtn.addEventListener("click", () => {
      copyText("ashleykou@gmail.com", "已複製聯絡信箱 ashleykou@gmail.com");
    });
  }
}

initSubpage().catch(console.error);
