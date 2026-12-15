/**
 * Global Persistent Studio Audio Player + YouTube / Vimeo MV Lightbox Modal
 * + Interactive Album Detail Modal.
 *
 * Behavior guarantees:
 * - Every track with a 30s streaming preview plays directly in the bottom studio player.
 * - Any track WITHOUT a 30s streaming preview automatically opens & plays its YouTube MV embed
 *   when clicking ▶︎ (matching user requirement #2).
 * - Clicking the dedicated MV button on any track opens the YouTube MV embed modal immediately.
 */

import { escHtml, renderRichSegments } from "./common.js";

class StudioPlayer {
  constructor() {
    this.audio = new Audio();
    this.audio.preload = "auto";
    this.queue = [];
    this.currentIndex = -1;
    this.currentTrack = null;
    this.listeners = new Set();
    this.initialized = false;
  }

  init() {
    if (this.initialized) return;
    this.initialized = true;
    this.mountDOM();
    this.bindAudioEvents();
  }

  mountDOM() {
    if (!document.getElementById("studio-player")) {
      const bar = document.createElement("div");
      bar.id = "studio-player";
      bar.className = "studio-player";
      bar.innerHTML = `
        <div class="studio-player-inner">
          <div class="player-track-meta">
            <img id="sp-cover" class="player-cover" src="/assets/media/cover-credit.jpg" alt="Album Cover" />
            <div class="player-titles">
              <div id="sp-song" class="player-song">準備試聽</div>
              <div id="sp-artist" class="player-artist"></div>
            </div>
          </div>
          <div class="player-center">
            <div class="player-buttons">
              <button class="player-ctrl" id="sp-prev" title="上一首">⏮</button>
              <button class="player-play-main" id="sp-toggle" title="播放 / 暫停">▶︎</button>
              <button class="player-ctrl" id="sp-next" title="下一首">⏭</button>
            </div>
            <div class="player-progress-row">
              <span class="player-time" id="sp-cur">0:00</span>
              <input type="range" id="sp-seek" class="player-seek" min="0" max="30" step="0.1" value="0" />
              <span class="player-time" id="sp-dur">0:30</span>
            </div>
          </div>
          <div class="player-right">
            <button class="mv-btn" id="sp-mv-btn" style="display:none;">▶︎ 觀看 MV</button>
            <a class="ext-link-btn" id="sp-apple-btn" href="#" target="_blank" rel="noopener" style="display:none;">Apple Music ↗</a>
            <button class="player-close" id="sp-close" title="關閉播放器">✕</button>
          </div>
        </div>
      `;
      document.body.appendChild(bar);
    }

    if (!document.getElementById("mv-modal-backdrop")) {
      const mv = document.createElement("div");
      mv.id = "mv-modal-backdrop";
      mv.className = "modal-backdrop mv-modal-backdrop";
      mv.innerHTML = `
        <div class="mv-modal" role="dialog" aria-modal="true">
          <div class="mv-modal-header">
            <div class="mv-modal-title-wrap">
              <div class="mv-modal-title" id="mv-modal-title">Official MV</div>
              <div class="mv-modal-sub" id="mv-modal-sub"></div>
            </div>
            <div style="display:flex;align-items:center;gap:10px;">
              <a id="mv-open-yt" class="ext-link-btn" href="#" target="_blank" rel="noopener">在 YouTube 開啟 ↗</a>
              <button class="modal-close" id="mv-modal-close" aria-label="關閉">✕</button>
            </div>
          </div>
          <div class="mv-player-frame" id="mv-player-frame"></div>
        </div>
      `;
      document.body.appendChild(mv);

      mv.addEventListener("click", (e) => {
        if (e.target === mv) this.closeMV();
      });
      document.getElementById("mv-modal-close").addEventListener("click", () => this.closeMV());
    }

    if (!document.getElementById("album-modal-backdrop")) {
      const am = document.createElement("div");
      am.id = "album-modal-backdrop";
      am.className = "modal-backdrop";
      am.innerHTML = `
        <div class="album-modal" role="dialog" aria-modal="true">
          <div class="modal-topbar">
            <span class="modal-cat" id="am-cat"></span>
            <button class="modal-close" id="am-close" aria-label="關閉">✕</button>
          </div>
          <div class="album-modal-body" id="am-body"></div>
        </div>
      `;
      document.body.appendChild(am);

      am.addEventListener("click", (e) => {
        if (e.target === am) this.closeAlbum();
      });
      document.getElementById("am-close").addEventListener("click", () => this.closeAlbum());
    }

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        if (document.getElementById("mv-modal-backdrop")?.classList.contains("open")) {
          this.closeMV();
        } else if (document.getElementById("album-modal-backdrop")?.classList.contains("open")) {
          this.closeAlbum();
        }
      }
    });

    // Player controls
    document.getElementById("sp-toggle").addEventListener("click", () => this.togglePlay());
    document.getElementById("sp-prev").addEventListener("click", () => this.step(-1));
    document.getElementById("sp-next").addEventListener("click", () => this.step(1));
    document.getElementById("sp-close").addEventListener("click", () => this.stop());
    document.getElementById("sp-seek").addEventListener("input", (e) => {
      if (!isNaN(this.audio.duration)) {
        this.audio.currentTime = parseFloat(e.target.value);
      }
    });
    document.getElementById("sp-mv-btn").addEventListener("click", () => {
      if (this.currentTrack?.youtubeId) {
        this.openMV({
          youtubeId: this.currentTrack.youtubeId,
          title: this.currentTrack.title,
          artist: this.currentTrack.artist,
        });
      }
    });
  }

  bindAudioEvents() {
    const fmt = (sec) => {
      if (!sec || isNaN(sec)) return "0:00";
      const m = Math.floor(sec / 60);
      const s = Math.floor(sec % 60);
      return `${m}:${String(s).padStart(2, "0")}`;
    };

    this.audio.addEventListener("timeupdate", () => {
      const seek = document.getElementById("sp-seek");
      const cur = document.getElementById("sp-cur");
      const dur = document.getElementById("sp-dur");
      if (seek && !isNaN(this.audio.duration)) {
        seek.max = this.audio.duration;
        seek.value = this.audio.currentTime;
        cur.textContent = fmt(this.audio.currentTime);
        dur.textContent = fmt(this.audio.duration);
      }
    });

    this.audio.addEventListener("play", () => this.syncUI());
    this.audio.addEventListener("pause", () => this.syncUI());
    this.audio.addEventListener("ended", () => {
      if (!this.step(1, true)) {
        this.syncUI();
      }
    });
  }

  onChange(fn) {
    this.listeners.add(fn);
  }

  notify() {
    this.listeners.forEach((fn) => fn(this.currentTrack, !this.audio.paused));
    this.refreshTrackButtons();
  }

  syncUI() {
    const btn = document.getElementById("sp-toggle");
    if (btn) btn.textContent = this.audio.paused ? "▶︎" : "❚❚";
    this.notify();
  }

  refreshTrackButtons() {
    document.querySelectorAll("[data-track-play-id]").forEach((el) => {
      const tid = el.getAttribute("data-track-play-id");
      const active = this.currentTrack && this.currentTrack.id === tid && !this.audio.paused;
      el.classList.toggle("playing", Boolean(active));
      el.textContent = active ? "❚❚" : "▶︎";
      const row = el.closest(".track-row");
      if (row) row.classList.toggle("is-playing", Boolean(this.currentTrack && this.currentTrack.id === tid));
    });
  }

  /**
   * Smart play: plays 30s audio preview if available;
   * otherwise automatically opens YouTube embed player (User requirement #2).
   */
  playTrack(track, queue = [], cover = "") {
    this.init();
    if (!track) return;

    // Toggle if already loaded in audio player
    if (track.previewUrl && this.currentTrack && this.currentTrack.id === track.id) {
      this.togglePlay();
      return;
    }

    if (track.previewUrl) {
      this.closeMV();
      const enriched = { ...track, cover: cover || track.cover || "" };
      this.queue = (queue && queue.length ? queue : [track]).map((t) => ({
        ...t,
        cover: cover || t.cover || "",
      }));
      this.currentIndex = this.queue.findIndex((t) => t.id === track.id);
      if (this.currentIndex < 0) this.currentIndex = 0;
      this.currentTrack = enriched;

      this.audio.src = track.previewUrl;
      this.audio.play().catch(() => {});

      const bar = document.getElementById("studio-player");
      bar.classList.add("visible");
      document.body.classList.add("has-player");

      const cov = document.getElementById("sp-cover");
      cov.src = enriched.cover || "/assets/media/cover-credit.jpg";
      document.getElementById("sp-song").textContent = enriched.title || enriched.displayText;
      document.getElementById("sp-artist").textContent = enriched.artist || "";

      const mvBtn = document.getElementById("sp-mv-btn");
      mvBtn.style.display = enriched.youtubeId ? "inline-flex" : "none";

      const apBtn = document.getElementById("sp-apple-btn");
      if (enriched.appleMusicUrl) {
        apBtn.href = enriched.appleMusicUrl;
        apBtn.style.display = "inline-flex";
      } else {
        apBtn.style.display = "none";
      }

      this.syncUI();
      return;
    }

    // No 30s streaming preview -> auto-play via YouTube embed!
    if (track.youtubeId) {
      this.audio.pause();
      this.openMV({
        youtubeId: track.youtubeId,
        title: track.title || track.displayText,
        artist: track.artist || "",
      });
    }
  }

  togglePlay() {
    if (!this.audio.src) return;
    if (this.audio.paused) this.audio.play().catch(() => {});
    else this.audio.pause();
  }

  step(delta, onlyWithPreview = false) {
    if (!this.queue.length) return false;
    let next = this.currentIndex + delta;
    while (next >= 0 && next < this.queue.length) {
      const cand = this.queue[next];
      if (!onlyWithPreview || cand.previewUrl) {
        if (cand.previewUrl) {
          this.playTrack(cand, this.queue, cand.cover);
          return true;
        }
      }
      next += delta;
    }
    return false;
  }

  stop() {
    this.audio.pause();
    this.audio.currentTime = 0;
    this.currentTrack = null;
    document.getElementById("studio-player")?.classList.remove("visible");
    document.body.classList.remove("has-player");
    this.notify();
  }

  openMV({ youtubeId, embedUrl, title, artist }) {
    this.init();
    this.audio.pause();
    const backdrop = document.getElementById("mv-modal-backdrop");
    const frame = document.getElementById("mv-player-frame");
    const openYt = document.getElementById("mv-open-yt");

    document.getElementById("mv-modal-title").textContent = title || "Official MV";
    document.getElementById("mv-modal-sub").textContent = artist || "";

    let src = embedUrl;
    if (!src && youtubeId) {
      src = `https://www.youtube.com/embed/${encodeURIComponent(youtubeId)}?autoplay=1&rel=0`;
    }
    if (youtubeId) {
      openYt.href = `https://www.youtube.com/watch?v=${encodeURIComponent(youtubeId)}`;
      openYt.style.display = "inline-flex";
    } else if (embedUrl) {
      openYt.href = embedUrl;
      openYt.textContent = "開啟原始影片 ↗";
      openYt.style.display = "inline-flex";
    } else {
      openYt.style.display = "none";
    }

    frame.innerHTML = `<iframe src="${escHtml(src)}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe>`;
    backdrop.classList.add("open");
  }

  closeMV() {
    const backdrop = document.getElementById("mv-modal-backdrop");
    const frame = document.getElementById("mv-player-frame");
    if (backdrop) backdrop.classList.remove("open");
    if (frame) frame.innerHTML = "";
  }

  openAlbum(release) {
    this.init();
    const backdrop = document.getElementById("album-modal-backdrop");
    const body = document.getElementById("am-body");
    document.getElementById("am-cat").textContent = release.rawCategory || release.category;

    const coverHtml = release.coverImage
      ? `<div class="album-modal-cover"><img src="${escHtml(release.coverImage)}" alt="${escHtml(release.artist)} - ${escHtml(release.albumTitle)}" /></div>`
      : `<div class="album-modal-cover">
          <div class="vinyl-placeholder">
            <span class="vinyl-cat">${escHtml(release.category)}</span>
            <div>
              <div class="vinyl-artist">${escHtml(release.artist)}</div>
              <div class="vinyl-album">${escHtml(release.albumTitle)}</div>
            </div>
          </div>
        </div>`;

    const awardsHtml = release.awards?.length
      ? `<div class="award-chips">${release.awards
          .map((a) => `<span class="award-chip">★ ${escHtml(a)}</span>`)
          .join("")}</div>`
      : "";

    const awardSet = new Set(release.awards || []);
    const filteredNotes = (release.notes || []).filter((n) => !awardSet.has((n.text || "").trim()));
    const notesHtml = filteredNotes.length
      ? `<div class="modal-notes">${filteredNotes
          .map((n) => `<div>${renderRichSegments(n.segments, n.text)}</div>`)
          .join("")}</div>`
      : "";

    // Embedded video in left column (e.g. Vimeo or YouTube video block in Notion)
    let embedHtml = "";
    if (release.videoEmbedUrl) {
      embedHtml = `<div class="video-embed-box"><iframe src="${escHtml(release.videoEmbedUrl)}" allow="autoplay; fullscreen; picture-in-picture" allowfullscreen></iframe></div>`;
    }

    // Tracklist or Full-album preview
    let tracksHtml = "";
    if (release.tracks && release.tracks.length > 0) {
      tracksHtml = `
        <div style="margin-top:20px;">
          <div class="section-eyebrow" style="margin-bottom:10px;">TRACKLIST (${release.tracks.length})</div>
          <div class="track-list" id="am-track-list">
            ${release.tracks
              .map((t, idx) => renderTrackRowHtml(t, idx, release.id))
              .join("")}
          </div>
        </div>
      `;
    } else if (release.albumPreview) {
      const ap = release.albumPreview;
      const synthTrack = {
        id: `${release.id}-sample`,
        title: ap.title || release.albumTitle,
        displayText: `代表曲試聽：《${ap.title || release.albumTitle}》`,
        artist: ap.artist || release.artist,
        previewUrl: ap.previewUrl,
        appleMusicUrl: ap.appleMusicUrl,
        youtubeId: ap.youtubeId,
        youtubeUrl: ap.youtubeUrl,
      };
      tracksHtml = `
        <div style="margin-top:20px;">
          <div class="section-eyebrow" style="margin-bottom:10px;">ALBUM PREVIEW</div>
          <div class="track-list" id="am-track-list">
            ${renderTrackRowHtml(synthTrack, 0, release.id)}
          </div>
        </div>
      `;
    }

    body.innerHTML = `
      <div class="album-modal-hero">
        ${coverHtml}
        <div>
          <div class="album-modal-artist">${escHtml(release.artist)}</div>
          <h2 class="album-modal-title">${escHtml(release.albumTitle)}</h2>
          ${awardsHtml}
          ${notesHtml}
        </div>
      </div>
      ${embedHtml}
      ${tracksHtml}
    `;

    // Bind play & MV click listeners inside modal
    const tracksForModal =
      release.tracks && release.tracks.length > 0
        ? release.tracks
        : release.albumPreview
        ? [
            {
              id: `${release.id}-sample`,
              title: release.albumPreview.title || release.albumTitle,
              displayText: release.albumPreview.title || release.albumTitle,
              artist: release.albumPreview.artist || release.artist,
              previewUrl: release.albumPreview.previewUrl,
              appleMusicUrl: release.albumPreview.appleMusicUrl,
              youtubeId: release.albumPreview.youtubeId,
            },
          ]
        : [];

    body.querySelectorAll("[data-track-play-id]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const tid = btn.getAttribute("data-track-play-id");
        const t = tracksForModal.find((x) => x.id === tid);
        if (t) this.playTrack(t, tracksForModal, release.coverImage);
      });
    });

    body.querySelectorAll("[data-mv-yt]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        this.openMV({
          youtubeId: btn.getAttribute("data-mv-yt"),
          title: btn.getAttribute("data-mv-title"),
          artist: btn.getAttribute("data-mv-artist"),
        });
      });
    });

    backdrop.classList.add("open");
    this.refreshTrackButtons();
  }

  closeAlbum() {
    document.getElementById("album-modal-backdrop")?.classList.remove("open");
  }
}

export function renderTrackRowHtml(t, idx) {
  const canPlay = Boolean(t.previewUrl || t.youtubeId);
  const playTooltip = t.previewUrl
    ? "直接播放 30 秒高音質試聽"
    : t.youtubeId
    ? "開啟 YouTube 內嵌播放"
    : "此曲目尚無公開串流試聽";

  const sourceHint = t.previewUrl
    ? "30s 試聽"
    : t.youtubeId
    ? "YouTube 播放"
    : "";

  const nonYtLink =
    t.notionHref && !t.youtubeId
      ? `<a class="ext-link-btn" href="${escHtml(t.notionHref)}" target="_blank" rel="noopener">連結 ↗</a>`
      : !canPlay
      ? `<a class="ext-link-btn" href="https://www.youtube.com/results?search_query=${encodeURIComponent(`${t.artist || ""} ${t.title || ""}`.trim())}" target="_blank" rel="noopener" title="前往 YouTube 搜尋此曲">搜尋 ↗</a>`
      : "";

  return `
    <div class="track-row">
      <button
        class="track-play-btn ${canPlay ? "" : "disabled"}"
        ${canPlay ? `data-track-play-id="${escHtml(t.id)}"` : "disabled"}
        title="${escHtml(playTooltip)}"
        aria-label="播放 ${escHtml(t.title)}"
      >▶︎</button>
      <div class="track-info">
        <div class="track-title">${escHtml(t.displayText || t.title)}</div>
        ${sourceHint ? `<div class="track-sub">${String(idx + 1).padStart(2, "0")} ・ ${sourceHint}</div>` : `<div class="track-sub">${String(idx + 1).padStart(2, "0")}</div>`}
      </div>
      <div class="track-actions">
        ${
          t.youtubeId
            ? `<button class="mv-btn" data-mv-yt="${escHtml(t.youtubeId)}" data-mv-title="${escHtml(t.title)}" data-mv-artist="${escHtml(t.artist || "")}">▶︎ MV</button>`
            : ""
        }
        ${nonYtLink}
      </div>
    </div>
  `;
}

export function renderAlbumTileHtml(r) {
  const hasMv = Boolean(r.videoYoutubeId || r.tracks?.some((t) => t.youtubeId));
  const trackCount = r.tracks?.length || 0;
  const mediaHtml = r.coverImage
    ? `<img src="${escHtml(r.coverImage)}" alt="${escHtml(r.artist)} - ${escHtml(r.albumTitle)}" loading="lazy" decoding="async" />`
    : `<div class="vinyl-placeholder">
        <span class="vinyl-cat">${escHtml(r.category)}</span>
        <div>
          <div class="vinyl-artist">${escHtml(r.artist)}</div>
          <div class="vinyl-album">${escHtml(r.albumTitle)}</div>
        </div>
      </div>`;

  return `
    <article class="album-tile" data-release-id="${escHtml(r.id)}" tabindex="0" role="button" aria-label="${escHtml(r.artist)} ${escHtml(r.albumTitle)}">
      ${mediaHtml}
      <div class="tile-badges">
        ${r.isAwarded ? `<span class="badge-award">★ 獲獎 / 入圍</span>` : `<span></span>`}
        ${hasMv ? `<span class="badge-mv">MV</span>` : ""}
      </div>
      <div class="tile-overlay">
        <div class="tile-artist">${escHtml(r.artist)}</div>
        <div class="tile-title">${escHtml(r.albumTitle)}</div>
        <div class="tile-meta">
          <span>${trackCount > 0 ? `${trackCount} 首曲目` : escHtml(r.category)}</span>
          <span class="tile-play-hint">▶︎ 試聽</span>
        </div>
      </div>
    </article>
  `;
}

export const studioPlayer = new StudioPlayer();
