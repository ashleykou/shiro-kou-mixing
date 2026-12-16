/**
 * Shared Site Utilities: Data loading, Header/Footer injection, Toast & Clipboard.
 */

let _siteDataPromise = null;

export function loadSiteData() {
  if (!_siteDataPromise) {
    _siteDataPromise = fetch("/data/site-data.json", { cache: "no-cache" }).then((r) => {
      if (!r.ok) throw new Error("Failed to load site data");
      return r.json();
    });
  }
  return _siteDataPromise;
}

export function escHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function showToast(msg) {
  let el = document.getElementById("site-toast");
  if (!el) {
    el = document.createElement("div");
    el.id = "site-toast";
    el.className = "toast";
    document.body.appendChild(el);
  }
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(el._timer);
  el._timer = setTimeout(() => el.classList.remove("show"), 2200);
}

export async function copyText(text, label = "已複製到剪貼簿") {
  try {
    await navigator.clipboard.writeText(text);
    showToast(label);
  } catch {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
    showToast(label);
  }
}

export function renderHeader(activeKey) {
  const host = document.getElementById("site-header");
  if (!host) return;
  const links = [
    { key: "home", href: "/", label: "首頁 Home" },
    { key: "credit", href: "/credit", label: "作品集 Credit" },
    { key: "mixing", href: "/mixing", label: "混音服務 Mix with me" },
    { key: "mastering", href: "/mastering", label: "線上母帶 Mastering" },
  ];

  host.className = "site-header";
  host.innerHTML = `
    <div class="site-header-inner">
      <a href="/" class="brand-lockup" aria-label="康小白 Shiro Kou 首頁">
        <img src="/assets/brand/ending-fairy-logo.png" alt="Ending Fairy Audio Engineering" class="brand-logo-img" />
        <span class="brand-text-stack">
          <span class="brand-name">康小白 SHIRO KOU</span>
          <span class="brand-sub">Mixing &amp; Mastering</span>
        </span>
      </a>
      <button class="nav-toggle" id="nav-toggle" aria-label="切換選單">☰</button>
      <nav class="site-nav" id="site-nav">
        ${links
          .map(
            (l) =>
              `<a href="${l.href}" class="nav-link ${activeKey === l.key ? "active" : ""}">${l.label}</a>`
          )
          .join("")}
        <a href="/gear" class="nav-pill-secondary ${activeKey === "gear" ? "active" : ""}" title="康小白錄音器材筆記">✍🏻 器材筆記</a>
      </nav>
    </div>
  `;

  const btn = document.getElementById("nav-toggle");
  const nav = document.getElementById("site-nav");
  if (btn && nav) {
    btn.addEventListener("click", () => {
      nav.classList.toggle("open");
      btn.textContent = nav.classList.contains("open") ? "✕" : "☰";
    });
  }
}

export function renderFooter(meta, { showHeroNote = false } = {}) {
  const host = document.getElementById("site-footer");
  if (!host) return;
  host.className = "site-footer";

  host.innerHTML = `
    <div class="container">
      <div class="footer-stack">
        <div class="footer-brand-row">
          <img src="/assets/brand/ending-fairy-logo.png" alt="Ending Fairy Audio Engineering" style="height:40px;width:auto;object-fit:contain;" />
          <div class="footer-brand-stack">
            <div class="brand-name">康小白 SHIRO KOU</div>
            <div class="brand-sub" style="margin-top:2px;">Ending Fairy Audio Engineering 結尾妖精聲音工程</div>
          </div>
        </div>
        <div class="footer-copy">
          聯絡信箱（來信請註明「混音」「Mixing」或是「母帶」「Mastering」字樣）：<a href="mailto:ashleykou@gmail.com">ashleykou@gmail.com</a>
        </div>
        <div class="footer-bottom-row">
          <div class="footer-links">
            <a href="/">首頁</a>
            <a href="/credit">作品集 Credit</a>
            <a href="/mixing">找我混音 Mix With Me</a>
            <a href="/mastering">線上母帶 Online Mastering</a>
            <a href="/gear">錄音器材筆記</a>
          </div>
          ${
            showHeroNote
              ? `<div class="footer-hero-note">*首圖為示意圖 &nbsp;/&nbsp; *Hero image is for illustrative purposes only.</div>`
              : ""
          }
        </div>
      </div>
    </div>
  `;
}

export function renderBookmarkCard(bm, { compact = false } = {}) {
  if (!bm || !bm.href) return "";
  const href = bm.href;
  const title = bm.title || href;
  const desc = bm.description && bm.description.trim() !== href.trim() ? bm.description.trim() : "";
  const img = bm.image || "";
  const fav = bm.favicon || "";
  const isRich = Boolean(img);
  const cls = ["bookmark-card", isRich ? "bookmark-card--rich" : "", compact ? "bookmark-card--compact" : ""]
    .filter(Boolean)
    .join(" ");

  return `
    <a class="${cls}" href="${escHtml(href)}" target="_blank" rel="noopener">
      ${
        isRich
          ? `<div class="bookmark-thumb"><img src="${escHtml(img)}" alt="${escHtml(title)}" loading="lazy" /></div>`
          : ""
      }
      <div class="bookmark-body">
        ${
          fav
            ? `<div class="bookmark-favicon-wrap"><img class="bookmark-favicon" src="${escHtml(fav)}" alt="" loading="lazy" /></div>`
            : ""
        }
        <div class="bookmark-title">${escHtml(title)}</div>
        ${desc ? `<div class="bookmark-desc">${escHtml(desc)}</div>` : ""}
        <div class="bookmark-url-row">
          <span class="bookmark-url">${escHtml(href)}</span>
          <span class="bookmark-ext" aria-hidden="true">↗</span>
        </div>
      </div>
    </a>
  `;
}

export function renderRichSegments(segments, fallbackText = "") {
  if (!segments || !segments.length) return escHtml(fallbackText);
  return segments
    .map((s) => {
      let cls = [];
      if (s.bold) cls.push("seg-bold");
      if (s.code) cls.push("seg-code");
      if (s.color && s.color.includes("red")) cls.push("seg-red");
      if (s.color && s.color.includes("blu")) cls.push("seg-blue");
      let inner = escHtml(s.text || "");
      if (s.italic) inner = `<em>${inner}</em>`;
      if (cls.length) inner = `<span class="${cls.join(" ")}">${inner}</span>`;
      if (s.href) {
        const isInternal = s.href.startsWith("/");
        const attrs = isInternal ? "" : `target="_blank" rel="noopener"`;
        return `<a href="${escHtml(s.href)}" ${attrs}>${inner}</a>`;
      }
      return inner;
    })
    .join("");
}
