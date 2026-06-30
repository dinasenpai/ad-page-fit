// ad-page-fit -- frontend logic
// No build step, no framework. Talks to the FastAPI backend at /api/analyze.

const API_BASE = ""; // same origin (FastAPI serves this page)
const MAX_ADS = 5;

const state = {
  ads: [{ id: 1, text: "", imageBase64: null, imageMediaType: null }],
  nextId: 2,
};

const elAdList = document.getElementById("ad-list");
const elAddAdBtn = document.getElementById("add-ad-btn");
const elAnalyzeBtn = document.getElementById("analyze-btn");
const elUrlInput = document.getElementById("url-input");
const elPanelRight = document.getElementById("panel-right");
const adEntryTemplate = document.getElementById("ad-entry-template");

function renderAdList() {
  elAdList.innerHTML = "";
  state.ads.forEach((ad, index) => {
    const node = adEntryTemplate.content.cloneNode(true);
    const wrapper = node.querySelector(".ad-entry");
    wrapper.dataset.id = ad.id;

    node.querySelector(".ad-entry-label").textContent = `SUBJECT ${index + 1}`;

    const removeBtn = node.querySelector(".remove-btn");
    removeBtn.style.visibility = state.ads.length > 1 ? "visible" : "hidden";
    removeBtn.addEventListener("click", () => removeAd(ad.id));

    const textarea = node.querySelector(".ad-textarea");
    textarea.value = ad.text;
    textarea.addEventListener("input", (e) => {
      ad.text = e.target.value;
    });

    const fileInput = node.querySelector(".img-input");
    fileInput.addEventListener("change", (e) => handleImageUpload(e, ad.id));

    const thumb = node.querySelector(".thumb");
    if (ad.imageBase64) {
      thumb.src = ad.imageBase64;
      thumb.hidden = false;
    }

    elAdList.appendChild(node);
  });

  elAddAdBtn.style.display = state.ads.length >= MAX_ADS ? "none" : "";
}

function addAd() {
  if (state.ads.length >= MAX_ADS) return;
  state.ads.push({
    id: state.nextId++,
    text: "",
    imageBase64: null,
    imageMediaType: null,
  });
  renderAdList();
}

function removeAd(id) {
  state.ads = state.ads.filter((a) => a.id !== id);
  renderAdList();
}

function handleImageUpload(event, adId) {
  const file = event.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = (e) => {
    const ad = state.ads.find((a) => a.id === adId);
    if (!ad) return;
    ad.imageBase64 = e.target.result; // data URL
    ad.imageMediaType = file.type || "image/png";
    renderAdList();
  };
  reader.readAsDataURL(file);
}

function showError(message) {
  elPanelRight.innerHTML = `<div class="error-box">${escapeHtml(message)}</div>`;
}

function showLoading() {
  elPanelRight.innerHTML = `
    <div class="loading-state">
      <div class="spinner"></div>
      <span>RUNNING TEST &mdash; FETCHING SUBJECT, COMPARING CONTINUITY...</span>
    </div>`;
}

function showEmpty() {
  elPanelRight.innerHTML = `
    <div class="empty-state">
      <div class="empty-icon"></div>
      <p>Chamber idle. Load a test subject and ad copy, then begin the test to view the continuity report.</p>
    </div>`;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function scoreColorVar(score) {
  if (score >= 70) return "var(--blue)";
  if (score >= 40) return "#b97300";
  return "var(--orange)";
}

function scoreHex(score) {
  if (score >= 70) return "#1a8fe3";
  if (score >= 40) return "#b97300";
  return "#ff6a13";
}

function statusBadge(status) {
  const map = {
    pass: ["badge-pass", "PASS"],
    warn: ["badge-warn", "WEAK"],
    fail: ["badge-fail", "FAIL"],
  };
  const [cls, label] = map[status] || map.warn;
  return `<span class="badge ${cls}">${label}</span>`;
}

async function runAnalysis() {
  const url = elUrlInput.value.trim();
  const validAds = state.ads.filter((a) => a.text.trim() || a.imageBase64);

  if (!url) {
    showError("NO TEST SUBJECT LOADED. Enter a landing page URL.");
    return;
  }
  if (!validAds.length) {
    showError("NO AD DATA LOADED. Add at least one ad with copy or a screenshot.");
    return;
  }

  elAnalyzeBtn.disabled = true;
  elAnalyzeBtn.textContent = "Testing...";
  showLoading();

  const payload = {
    landing_page_url: url,
    ads: validAds.map((a) => ({
      text: a.text || "",
      image_base64: a.imageBase64 || null,
      image_media_type: a.imageMediaType || null,
    })),
  };

  try {
    const res = await fetch(`${API_BASE}/api/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      throw new Error(errBody.detail || `Request failed with status ${res.status}`);
    }

    const report = await res.json();
    renderReport(report);
  } catch (err) {
    showError(err.message || "TEST FAILED. Something went wrong during analysis.");
  } finally {
    elAnalyzeBtn.disabled = false;
    elAnalyzeBtn.textContent = "Run test again";
  }
}

function renderReport(report) {
  const overall = report.overall_score ?? 0;
  const dims = report.dimensions || [];
  const clusters = report.clusters || [];

  const ringR = 22;
  const circ = 2 * Math.PI * ringR;
  const dash = circ * (overall / 100);
  const ringColor = scoreHex(overall);

  const dimsHtml = dims
    .map((d) => {
      const sc = d.score ?? 0;
      const wireColor = scoreColorVar(sc);
      const nodeGlyph = sc >= 70 ? "&#10003;" : sc >= 40 ? "~" : "&#10007;";
      return `
        <div class="dim-card">
          <div class="dim-head">
            <span class="dim-name">${escapeHtml((d.name || "").toUpperCase())}</span>
            ${statusBadge(d.status)}
          </div>
          <div class="wire-row">
            <span class="wire-tag">ad</span>
            <div class="wire-line" style="background:${wireColor}"></div>
            <div class="wire-node" style="background:${wireColor};color:#eef0ef">${nodeGlyph}</div>
            <div class="wire-line" style="background:${sc >= 70 ? wireColor : "var(--grid-line)"}"></div>
            <span class="wire-tag">page</span>
          </div>
          <div class="gap-bar-row">
            <div class="gap-bar-track"><div class="gap-bar-fill" style="width:${sc}%;background:${wireColor}"></div></div>
            <span class="gap-score" style="color:${wireColor}">${sc}</span>
          </div>
          <p class="dim-finding">${escapeHtml(d.finding || "")}</p>
          ${d.recommendation ? `<p class="dim-rec">${escapeHtml(d.recommendation)}</p>` : ""}
        </div>`;
    })
    .join("");

  const clustersHtml = clusters.length
    ? clusters
        .map((c) => {
          const adLabels = (c.ad_indices || []).map((i) => `Subject ${i + 1}`).join(", ");
          const sections = (c.tailored_sections || [])
            .map((s) => `<span class="section-pill">${escapeHtml(s)}</span>`)
            .join("");
          return `
            <div class="cluster-card">
              <div class="cluster-head">
                <span class="cluster-dot"></span>
                <span class="cluster-angle">${escapeHtml(c.angle || "")}</span>
              </div>
              <span class="cluster-ads">${escapeHtml(adLabels)}</span>
              <div class="cluster-sections">${sections}</div>
            </div>`;
        })
        .join("")
    : `<div class="empty-state" style="margin:24px auto"><p>Not enough subjects to cluster. Add 2+ ads to sort by angle.</p></div>`;

  elPanelRight.innerHTML = `
    <div class="tab-row">
      <button class="tab active" id="tab-gaps">Gap report</button>
      <button class="tab" id="tab-clusters">Angle clusters</button>
    </div>

    <div id="view-gaps">
      <div class="overall-score">
        <div class="score-ring-wrap">
          <svg width="56" height="56" viewBox="0 0 56 56" aria-hidden="true">
            <circle cx="28" cy="28" r="${ringR}" fill="none" stroke="#d4d7d5" stroke-width="4"/>
            <circle cx="28" cy="28" r="${ringR}" fill="none" stroke="${ringColor}" stroke-width="4"
              stroke-dasharray="${dash.toFixed(1)} ${circ.toFixed(1)}"
              stroke-linecap="round" transform="rotate(-90 28 28)"/>
            <text x="28" y="33" text-anchor="middle" font-size="13" font-weight="700" fill="${ringColor}" font-family="'Oswald', sans-serif">${overall}</text>
          </svg>
        </div>
        <div class="score-meta">
          <span class="score-meta-label">Continuity score</span>
          <span class="score-verdict">${escapeHtml(report.overall_verdict || "")}</span>
          <span class="score-url"><a href="${escapeHtml(report.landing_page_url)}" target="_blank" rel="noopener">${escapeHtml((report.landing_page_title || report.landing_page_url || "").slice(0, 60))}</a></span>
        </div>
      </div>

      <div class="dims-wrap" style="margin-top:16px">
        ${dimsHtml}
      </div>
    </div>

    <div id="view-clusters" style="display:none">
      <p class="clusters-intro">${clusters.length ? `${state.ads.length} SUBJECT(S) SORTED INTO ${clusters.length} ANGLE CLUSTER(S). Each cluster benefits from its own tailored page variant or section.` : ""}</p>
      <div class="clusters-wrap" style="margin-top:10px">${clustersHtml}</div>
    </div>
  `;

  document.getElementById("tab-gaps").addEventListener("click", () => switchTab("gaps"));
  document.getElementById("tab-clusters").addEventListener("click", () => switchTab("clusters"));
}

function switchTab(tab) {
  document.getElementById("tab-gaps").classList.toggle("active", tab === "gaps");
  document.getElementById("tab-clusters").classList.toggle("active", tab === "clusters");
  document.getElementById("view-gaps").style.display = tab === "gaps" ? "" : "none";
  document.getElementById("view-clusters").style.display = tab === "clusters" ? "" : "none";
}

elAddAdBtn.addEventListener("click", addAd);
elAnalyzeBtn.addEventListener("click", runAnalysis);

renderAdList();
showEmpty();
