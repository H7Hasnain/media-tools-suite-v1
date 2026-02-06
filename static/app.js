const API_BASE = "";

function getApiKey() {
  return document.getElementById("app-api-key") ? document.getElementById("app-api-key").value : "123456";
}

function getAuthHeaders() {
  return {
    "X-API-Key": getApiKey()
  };
}

function formatError(text) {
  return text.replace(/\n/g, "<br>");
}

// Tab switching
document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    tab.classList.add("active");
    document.getElementById(tab.dataset.tab).classList.add("active");
  });
});

// Video Download - Two-step flow
const fetchQualityBtn = document.getElementById("fetch-quality-btn");
const downloadBtn = document.getElementById("download-btn");
const qualityStep = document.getElementById("quality-step");
const downloadUrlInput = document.getElementById("download-url");
const downloadQualitySelect = document.getElementById("download-quality");
const videoPreview = document.getElementById("video-preview");
const downloadStatus = document.getElementById("download-status");
const downloadResult = document.getElementById("download-result");

let currentFormats = [];
let currentInfo = null;

fetchQualityBtn.addEventListener("click", async () => {
  const url = downloadUrlInput.value.trim();
  if (!url) {
    downloadStatus.classList.remove("hidden");
    downloadStatus.className = "status error";
    downloadStatus.textContent = "Enter a video URL first";
    return;
  }

  fetchQualityBtn.disabled = true;
  downloadStatus.classList.remove("hidden");
  downloadStatus.className = "status loading";
  downloadStatus.textContent = "Fetching available qualities...";
  downloadResult.classList.add("hidden");
  qualityStep.classList.add("hidden");

  try {
    const res = await fetch(`${API_BASE}/api/formats`, {
      method: "POST",
      headers: { 
        ...getAuthHeaders(),
        "Content-Type": "application/json" 
      },
      body: JSON.stringify({
        url,
        browser: document.getElementById("download-browser").value
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Could not fetch formats");

    currentInfo = data.info;
    currentFormats = data.formats || [];

    downloadQualitySelect.innerHTML = currentFormats
      .map((f) => `<option value="${f.id}">${f.label}</option>`)
      .join("");

    if (currentInfo?.thumbnail) {
      videoPreview.innerHTML = `
        <div class="preview-card">
          <img src="${currentInfo.thumbnail}" alt="Thumbnail">
          <div class="preview-info">
            <strong>${currentInfo.title || "Video"}</strong>
            ${currentInfo.duration ? `<span>${Math.floor(currentInfo.duration / 60)}:${String(currentInfo.duration % 60).padStart(2, "0")}</span>` : ""}
          </div>
        </div>
      `;
    } else {
      videoPreview.innerHTML = currentInfo?.title
        ? `<div class="preview-info"><strong>${currentInfo.title}</strong></div>`
        : "";
    }

    qualityStep.classList.remove("hidden");
    downloadStatus.className = "status success";
    downloadStatus.textContent = "Select quality and click Download";
  } catch (err) {
    downloadStatus.className = "status error";
    downloadStatus.textContent = err.message;
  }
  fetchQualityBtn.disabled = false;
});

downloadBtn.addEventListener("click", async () => {
  const url = downloadUrlInput.value.trim();
  const formatId = downloadQualitySelect.value;
  const audioOnly = document.getElementById("download-audio")?.checked ?? false;
  const simpleMode = document.getElementById("download-simple")?.checked ?? false;

  if (!url) {
    downloadStatus.className = "status error";
    downloadStatus.textContent = "Enter URL and fetch qualities first";
    return;
  }

  downloadBtn.disabled = true;
  downloadResult.classList.add("hidden");
  downloadStatus.classList.remove("hidden");
  downloadStatus.className = "status loading";
  downloadStatus.textContent = "Downloading...";

  try {
    const res = await fetch(`${API_BASE}/api/download`, {
      method: "POST",
      headers: { 
        ...getAuthHeaders(),
        "Content-Type": "application/json" 
      },
      body: JSON.stringify({
        url,
        format_id: formatId,
        audio_only: audioOnly,
        simple_mode: simpleMode,
        browser: document.getElementById("download-browser").value
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Download failed to start");

    pollDownloadStatus(data.task_id);
  } catch (err) {
    downloadStatus.className = "status error";
    downloadStatus.textContent = err.message;
    downloadBtn.disabled = false;
  }
});

function pollDownloadStatus(taskId) {
  const pollInterval = 800;

  const poll = () => {
    fetch(`${API_BASE}/api/download/status/${taskId}`, { headers: getAuthHeaders() })
      .then((r) => r.json())
      .then((data) => {
        if (data.status === "downloading" || data.status === "pending") {
          downloadStatus.className = "status loading";
          downloadStatus.textContent = data.message || "Downloading...";
          setTimeout(poll, pollInterval);
        } else if (data.status === "completed") {
          downloadStatus.className = "status success";
          downloadStatus.textContent = "Done! Click below to save.";
          downloadResult.classList.remove("hidden");
          downloadResult.innerHTML = `
            <a href="${API_BASE}/api/download/file/${taskId}?api_key=${getApiKey()}" class="btn primary download-file-btn" download>
              Download ${data.filename || "video"}
            </a>
          `;
          downloadBtn.disabled = false;
        } else {
          downloadStatus.className = "status error";
          let errText = data.error || "Download failed";
          if (errText.toLowerCase().includes("403") || errText.toLowerCase().includes("forbidden")) {
            errText += " — Try Simple mode checkbox";
          }
          downloadStatus.innerHTML = formatError(errText);
          downloadBtn.disabled = false;
        }
      })
      .catch((err) => {
        downloadStatus.className = "status error";
        downloadStatus.textContent = err.message;
        downloadBtn.disabled = false;
      });
  };

  poll();
}

// Metadata Scraper
const metadataForm = document.getElementById("metadata-form");
const metadataBtn = document.getElementById("metadata-btn");
const metadataStatus = document.getElementById("metadata-status");
const metadataResult = document.getElementById("metadata-result");

metadataForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = document.getElementById("metadata-url").value.trim();

  metadataBtn.disabled = true;
  metadataResult.classList.add("hidden");
  metadataStatus.classList.remove("hidden");
  metadataStatus.className = "status loading";
  metadataStatus.textContent = "Fetching metadata...";

  try {
    const res = await fetch(`${API_BASE}/api/metadata`, {
      method: "POST",
      headers: { 
        ...getAuthHeaders(),
        "Content-Type": "application/json" 
      },
      body: JSON.stringify({
        url,
        browser: document.getElementById("metadata-browser").value
      }),
    });
    const data = await res.json();

    if (!res.ok) throw new Error(data.error || "Metadata fetch failed");

    metadataStatus.className = "status success";
    metadataStatus.textContent = "Metadata fetched successfully";
    metadataResult.classList.remove("hidden");
    metadataResult.innerHTML = formatMetadata(data);
  } catch (err) {
    metadataStatus.className = "status error";
    metadataStatus.textContent = err.message;
  }
  metadataBtn.disabled = false;
});

function formatMetadata(meta) {
  const rows = [];
  const labels = {
    title: "Title",
    platform: "Platform",
    video_id: "Video ID",
    channel: "Channel",
    channel_subscriber_count: "Subscribers",
    view_count: "Views",
    like_count: "Likes",
    dislike_count: "Dislikes",
    comment_count: "Comments",
    duration: "Duration",
    upload_date: "Uploaded",
    keywords: "Keywords/Tags",
  };

  // Custom display for thumbnail first
  if (meta.thumbnail) {
    rows.push(`
      <div class="video-preview">
        <div class="preview-card">
          <img src="${meta.thumbnail}" alt="Thumbnail">
          <div class="preview-info">
            <strong>${meta.title || "Video"}</strong>
            <span>${meta.duration ? `${Math.floor(meta.duration / 60)}:${String(meta.duration % 60).padStart(2, "0")}` : "0:00"}</span>
            <button class="btn primary" style="padding:0.4rem 0.8rem; font-size:0.75rem; margin-top:0.5rem; width:fit-content" onclick="downloadImage('${meta.thumbnail}', 'thumbnail.jpg')">Download Thumbnail</button>
          </div>
        </div>
      </div>
    `);
  }

  const gridRows = [];
  for (const [k, v] of Object.entries(meta)) {
    if (v === null || v === undefined || v === "" || k === "thumbnail" || k === "title" || k === "transcript") continue;
    let val = Array.isArray(v) ? v.slice(0, 15).join(", ") : String(v);

    if (k === "channel_url" && val.startsWith("http")) val = `<a href="${val}" target="_blank" style="color:var(--accent);text-decoration:none">View Channel</a>`;
    if (k === "duration" && typeof v === "number") val = `${Math.floor(v / 60)}:${String(v % 60).padStart(2, "0")}`;
    if (k === "description") continue;

    if (labels[k]) {
      gridRows.push(`<div class="meta-label">${labels[k]}</div><div class="meta-value">${val}</div>`);
    }
  }

  rows.push(`<div class="meta-grid">${gridRows.join("")}</div>`);

  if (meta.description) {
    rows.push(`
      <div style="margin-top:1.5rem">
        <span class="step-title">Description</span>
        <div style="background:#000; padding:1.2rem; border-radius:10px; border:1px solid var(--border); font-size:0.9rem; line-height:1.6; color:var(--text-muted); max-height:150px; overflow:auto">
          ${meta.description.replace(/\n/g, "<br>")}
        </div>
      </div>
    `);
  }

  if (meta.transcript) {
    rows.push(`
      <div style="margin-top:2rem; border-top:1px solid var(--border); padding-top:1.5rem">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:1rem">
          <span class="step-title" style="margin:0">Transcription (AI Extracted)</span>
          <div style="display:flex; gap:0.5rem">
            <button class="btn primary" style="padding:0.5rem 1rem; font-size:0.8rem" onclick="copyText(this, \`${meta.transcript.replace(/`/g, '\\`').replace(/\$/g, '\\$')}\`)">Copy</button>
            <button class="btn primary" style="padding:0.5rem 1rem; font-size:0.8rem; background:var(--accent-hover)" onclick="downloadTranscript('${meta.url}')">Save as .txt</button>
          </div>
        </div>
        <div style="background:#000; padding:1.2rem; border-radius:10px; border:1px solid var(--border); font-size:0.9rem; line-height:1.7; color:var(--text); max-height:400px; overflow:auto; font-family:var(--font-mono)">
          ${meta.transcript}
        </div>
      </div>
    `);
  }

  return rows.join("");
}

function copyText(btn, text) {
  navigator.clipboard.writeText(text);
  const oldText = btn.textContent;
  btn.textContent = "Copied!";
  setTimeout(() => btn.textContent = oldText, 2000);
}

async function downloadImage(imageSrc, name) {
  try {
    const response = await fetch(imageSrc);
    const blob = await response.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = name || "image.jpg";
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
  } catch (e) {
    window.open(imageSrc, "_blank");
  }
}

// Background Remover
const backgroundForm = document.getElementById("background-form");
const backgroundBtn = document.getElementById("background-btn");
const backgroundStatus = document.getElementById("background-status");
const backgroundResult = document.getElementById("background-result");

backgroundForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fileInput = document.getElementById("background-file");
  const model = document.getElementById("background-model").value;

  if (!fileInput.files.length) {
    backgroundStatus.classList.remove("hidden");
    backgroundStatus.className = "status error";
    backgroundStatus.textContent = "Please select an image";
    return;
  }

  const formData = new FormData();
  formData.append("file", fileInput.files[0]);
  formData.append("model", document.getElementById("background-model").value);
  formData.append("enhance", document.getElementById("background-enhance").checked);

  backgroundBtn.disabled = true;
  backgroundResult.classList.add("hidden");
  backgroundStatus.classList.remove("hidden");
  backgroundStatus.className = "status loading";
  backgroundStatus.textContent = "Removing background...";

  try {
    const res = await fetch(`${API_BASE}/api/remove-background`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: formData,
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error || "Background removal failed");
    }

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);

    backgroundStatus.className = "status success";
    backgroundStatus.textContent = "Done!";
    backgroundResult.classList.remove("hidden");
    backgroundResult.innerHTML = `
      <div class="preview-row">
        <div>
          <p style="margin:0 0 0.5rem;color:var(--text-muted);font-size:0.85rem">Result</p>
          <img src="${url}" alt="Result">
        </div>
      </div>
      <a href="${url}" download="nobg.png" class="btn primary" style="margin-top:1rem;display:inline-block">Download PNG</a>
    `;
    fileInput.value = "";
  } catch (err) {
    backgroundStatus.className = "status error";
    backgroundStatus.textContent = err.message;
  }
  backgroundBtn.disabled = false;
});

// Website Scraper
const scraperForm = document.getElementById("scraper-form");
const scraperBtn = document.getElementById("scraper-btn");
const scraperStatus = document.getElementById("scraper-status");
const scraperResult = document.getElementById("scraper-result");

scraperForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = document.getElementById("scraper-url").value.trim();
  const waitPatterns = document.getElementById("scraper-wait").value;

  scraperBtn.disabled = true;
  scraperResult.classList.add("hidden");
  scraperStatus.classList.remove("hidden");
  scraperStatus.className = "status loading";
  scraperStatus.textContent = "Scraping website (processing JS)...";

  try {
    const res = await fetch(`${API_BASE}/api/scrape-js`, {
      method: "POST",
      headers: { 
        ...getAuthHeaders(),
        "Content-Type": "application/json" 
      },
      body: JSON.stringify({ url, wait_until: waitPatterns }),
    });
    const data = await res.json();

    if (!res.ok) throw new Error(data.error || "Scrape failed");

    scraperStatus.className = "status success";
    scraperStatus.textContent = "Website scraped successfully";
    scraperResult.classList.remove("hidden");

    // Display result: title and content preview
    scraperResult.innerHTML = `
      <div class="meta-grid">
        <div class="meta-label">Page Title</div>
        <div class="meta-value" style="font-weight:600">${data.title || "Untitled Page"}</div>
        <div class="meta-label">Address</div>
        <div class="meta-value"><a href="${data.url}" target="_blank" style="color:var(--accent); text-decoration:none">${data.url}</a></div>
      </div>
      <div style="margin-top:2rem">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.75rem">
          <span style="color:var(--text-muted); font-size:0.85rem; font-weight:600; text-transform:uppercase">Extracted Content Preview</span>
          <button class="btn primary" style="padding:0.5rem 1rem; font-size:0.8rem; border-radius:6px" id="copy-scraper-btn">Copy to Clipboard</button>
        </div>
        <div style="background:#000; padding:1.5rem; border-radius:10px; border:1px solid var(--border)">
          <pre style="max-height:400px; overflow:auto; font-size:0.9rem; line-height:1.6; color:#d1d5db" id="scraper-content-pre"></pre>
        </div>
      </div>
    `;

    const pre = document.getElementById("scraper-content-pre");
    pre.textContent = data.content || "No text content found.";

    document.getElementById("copy-scraper-btn").addEventListener("click", () => {
      navigator.clipboard.writeText(data.content);
      const btn = document.getElementById("copy-scraper-btn");
      const oldText = btn.textContent;
      btn.textContent = "Copied!";
      setTimeout(() => btn.textContent = oldText, 2000);
    });

  } catch (err) {
    scraperStatus.className = "status error";
    scraperStatus.textContent = err.message;
  }
  scraperBtn.disabled = false;
});

// Download Transcript Function
async function downloadTranscript(url) {
  try {
    const res = await fetch(`${API_BASE}/api/metadata/transcript`, {
      method: "POST",
      headers: { 
        ...getAuthHeaders(),
        "Content-Type": "application/json" 
      },
      body: JSON.stringify({ url }),
    });
    if (!res.ok) throw new Error("Failed to download transcript");
    const blob = await res.blob();
    const downloadUrl = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = downloadUrl;
    a.download = "transcript.txt";
    document.body.appendChild(a);
    a.click();
    URL.revokeObjectURL(downloadUrl);
  } catch (err) {
    alert(err.message);
  }
}

// Media Compressor
const compressForm = document.getElementById("compress-form");
const compressBtn = document.getElementById("compress-btn");
const compressStatus = document.getElementById("compress-status");
const compressResult = document.getElementById("compress-result");

compressForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fileInput = document.getElementById("compress-file");
  const mode = document.getElementById("compress-mode").value;

  if (!fileInput.files.length) {
    compressStatus.classList.remove("hidden");
    compressStatus.className = "status error";
    compressStatus.textContent = "Please select a file";
    return;
  }

  const formData = new FormData();
  formData.append("file", fileInput.files[0]);
  formData.append("mode", mode);

  compressBtn.disabled = true;
  compressResult.classList.add("hidden");
  compressStatus.classList.remove("hidden");
  compressStatus.className = "status loading";
  compressStatus.textContent = "Compressing media... (This may take a minute for videos)";

  try {
    const res = await fetch(`${API_BASE}/api/compress`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: formData,
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error || "Compression failed");
    }

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `compressed_${fileInput.files[0].name}`;
    document.body.appendChild(a);
    a.click();
    URL.revokeObjectURL(url);

    compressStatus.className = "status success";
    compressStatus.textContent = "Compression success!";
    compressResult.classList.remove("hidden");
    fileInput.value = "";
  } catch (err) {
    compressStatus.className = "status error";
    compressStatus.textContent = err.message;
  }
  compressBtn.disabled = false;
});

// AI Dubbing — use button click so request always goes to /api/dubbing (no form submit)
const dubbingBtn = document.getElementById("dubbing-btn");
const dubbingStatus = document.getElementById("dubbing-status");
const dubbingResult = document.getElementById("dubbing-result");
const dubbingDownloadBtn = document.getElementById("dubbing-download-btn");
const dubbingVoiceProvider = document.getElementById("dubbing-voice-provider");
const dubbingElevenLabsFields = document.getElementById("dubbing-elevenlabs-fields");

function toggleDubbingElevenLabsFields() {
  if (!dubbingVoiceProvider || !dubbingElevenLabsFields) return;
  const useEleven = dubbingVoiceProvider.value === "elevenlabs";
  dubbingElevenLabsFields.style.display = useEleven ? "" : "none";
  const apiKeyEl = document.getElementById("dubbing-api-key");
  const voiceIdEl = document.getElementById("dubbing-voice-id");
  if (apiKeyEl) apiKeyEl.required = useEleven;
  if (voiceIdEl) voiceIdEl.required = useEleven;
}
if (dubbingVoiceProvider) {
  dubbingVoiceProvider.addEventListener("change", toggleDubbingElevenLabsFields);
  toggleDubbingElevenLabsFields();
}

async function startDubbing() {
  const fileInput = document.getElementById("dubbing-file");
  const youtubeUrlInput = document.getElementById("dubbing-youtube-url");
  const youtubeUrl = (youtubeUrlInput && youtubeUrlInput.value) ? String(youtubeUrlInput.value).trim() : "";
  const hasFile = fileInput && fileInput.files && fileInput.files.length > 0;

  if (!youtubeUrl && !hasFile) {
    alert("Enter a YouTube URL or upload a video file — one is enough.");
    return;
  }

  const voiceProvider = (dubbingVoiceProvider && dubbingVoiceProvider.value === "elevenlabs") ? "elevenlabs" : "free";
  const freeVoice = (dubbingVoiceProvider && dubbingVoiceProvider.value === "free-male") ? "male" : "female";

  if (voiceProvider === "elevenlabs") {
    const apiKey = document.getElementById("dubbing-api-key") && document.getElementById("dubbing-api-key").value;
    const voiceId = document.getElementById("dubbing-voice-id") && document.getElementById("dubbing-voice-id").value;
    if (!apiKey || !voiceId) {
      alert("Please enter ElevenLabs API Key and Voice ID");
      return;
    }
  }

  const formData = new FormData();
  formData.append("youtube_url", youtubeUrl);
  if (hasFile) formData.append("file", fileInput.files[0]);
  formData.append("voice_provider", voiceProvider);
  formData.append("free_voice", freeVoice);
  formData.append("groq_api_key", (document.getElementById("dubbing-groq-api-key") && document.getElementById("dubbing-groq-api-key").value) || "");
  formData.append("api_key", (document.getElementById("dubbing-api-key") && document.getElementById("dubbing-api-key").value) || "");
  formData.append("voice_id", (document.getElementById("dubbing-voice-id") && document.getElementById("dubbing-voice-id").value) || "");
  formData.append("from_lang", (document.getElementById("dubbing-from-lang") && document.getElementById("dubbing-from-lang").value) || "auto");
  formData.append("target_lang", (document.getElementById("dubbing-lang") && document.getElementById("dubbing-lang").value) || "auto");

  dubbingBtn.disabled = true;
  dubbingResult.classList.add("hidden");
  dubbingStatus.classList.remove("hidden");
  dubbingStatus.className = "status loading";
  dubbingStatus.textContent = "Starting…";
  const progressWrap = document.getElementById("dubbing-progress-wrap");
  const progressText = document.getElementById("dubbing-progress-text");
  const progressPct = document.getElementById("dubbing-progress-pct");
  const progressBar = document.getElementById("dubbing-progress-bar");
  if (progressWrap) progressWrap.classList.remove("hidden");
  if (progressBar) progressBar.style.width = "0%";
  if (progressPct) progressPct.textContent = "0%";
  if (progressText) progressText.textContent = "Initializing…";

  try {
    const res = await fetch(`${API_BASE}/api/dubbing`, { method: "POST", headers: getAuthHeaders(), body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Dubbing failed to start");
    pollDubbingStatus(data.task_id);
  } catch (err) {
    dubbingStatus.className = "status error";
    dubbingStatus.textContent = err.message;
    dubbingBtn.disabled = false;
    if (progressWrap) progressWrap.classList.add("hidden");
  }
}

if (dubbingBtn) dubbingBtn.addEventListener("click", startDubbing);

function pollDubbingStatus(taskId) {
  const progressWrap = document.getElementById("dubbing-progress-wrap");
  const progressText = document.getElementById("dubbing-progress-text");
  const progressPct = document.getElementById("dubbing-progress-pct");
  const progressBar = document.getElementById("dubbing-progress-bar");
  const interval = setInterval(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/dubbing/status/${taskId}`, { headers: getAuthHeaders() });
      const data = await res.json();

      const msg = data.message || "Processing…";
      const pct = typeof data.progress === "number" ? data.progress : 0;
      if (progressText) progressText.textContent = msg;
      if (progressPct) progressPct.textContent = pct + "%";
      if (progressBar) progressBar.style.width = pct + "%";
      dubbingStatus.textContent = msg;

      if (data.status === "completed") {
        clearInterval(interval);
        if (progressWrap) progressWrap.classList.add("hidden");
        dubbingStatus.className = "status success";
        dubbingStatus.textContent = "Dubbing complete!";
        dubbingResult.classList.remove("hidden");
        dubbingBtn.disabled = false;
        dubbingDownloadBtn.onclick = () => {
          location.href = `${API_BASE}/api/dubbing/file/${taskId}?api_key=${getApiKey()}`;
        };
      } else if (data.status === "failed") {
        clearInterval(interval);
        if (progressWrap) progressWrap.classList.add("hidden");
        dubbingStatus.className = "status error";
        dubbingStatus.textContent = data.error || "Dubbing process failed";
        dubbingBtn.disabled = false;
      }
    } catch (err) {
      clearInterval(interval);
      if (progressWrap) progressWrap.classList.add("hidden");
      dubbingStatus.className = "status error";
      dubbingStatus.textContent = "Status check failed";
      dubbingBtn.disabled = false;
    }
  }, 1000);
}
