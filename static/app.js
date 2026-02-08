const API_BASE = "";

// === Authentication State ===
let sessionToken = localStorage.getItem("session_token");
let userApiKey = null;

function getAuthHeaders() {
  const headers = {};
  if (sessionToken) headers["X-Session-Token"] = sessionToken;
  if (userApiKey) headers["X-API-Key"] = userApiKey;
  return headers;
}

function updateUIForLogin(isLoggedIn, apiKey = null, email = null) {
  const loginOverlay = document.getElementById("login-overlay");
  const authBtn = document.getElementById("auth-btn");
  const displayApiKey = document.getElementById("display-api-key");
  const apiKeyContainer = displayApiKey.parentElement;

  if (isLoggedIn) {
    loginOverlay.classList.add("hidden");
    authBtn.textContent = "Logout";
    userApiKey = apiKey;
    if (apiKey && displayApiKey) {
      displayApiKey.textContent = apiKey;
      apiKeyContainer.classList.remove("hidden");
    }
  } else {
    // Do not hide main app
    authBtn.textContent = "Login";
    userApiKey = null;
    if (displayApiKey) {
      displayApiKey.textContent = "Log in to view";
      // apiKeyContainer.classList.add("hidden"); // Optional: hide entire line
    }
  }
}

// === Login Logic ===
document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const email = document.getElementById("login-email").value;
  const password = document.getElementById("login-password").value;
  const errorDiv = document.getElementById("login-error");

  errorDiv.classList.add("hidden");

  try {
    const res = await fetch(`${API_BASE}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password })
    });
    const data = await res.json();

    if (!res.ok) throw new Error(data.error || "Login failed");

    sessionToken = data.session_token;
    localStorage.setItem("session_token", sessionToken);
    updateUIForLogin(true, data.api_key, data.email);

  } catch (err) {
    errorDiv.textContent = err.message;
    errorDiv.classList.remove("hidden");
    errorDiv.className = "status error";
  }
});

const authBtn = document.getElementById("auth-btn");
if (authBtn) {
  authBtn.addEventListener("click", async () => {
    if (sessionToken) {
      // Logout
      try {
        await fetch(`${API_BASE}/api/auth/logout`, {
          method: "POST",
          headers: getAuthHeaders()
        });
      } catch (e) { }
      localStorage.removeItem("session_token");
      sessionToken = null;
      updateUIForLogin(false);
    } else {
      // Show Login Modal
      document.getElementById("login-overlay").classList.remove("hidden");
    }
  });
}

// Close modal when clicking outside
document.getElementById("login-overlay").addEventListener("click", (e) => {
  if (e.target.id === "login-overlay") {
    e.target.classList.add("hidden");
  }
});

// Initial Session Check
(async () => {
  if (sessionToken) {
    try {
      const res = await fetch(`${API_BASE}/api/auth/verify`, { headers: getAuthHeaders() });
      const data = await res.json();
      if (res.ok && data.status === "valid") {
        updateUIForLogin(true, data.api_key);
      } else {
        throw new Error("Invalid session");
      }
    } catch (e) {
      localStorage.removeItem("session_token");
      sessionToken = null;
      updateUIForLogin(false);
    }
  } else {
    updateUIForLogin(false);
  }
})();


// === Tab Switching ===
document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    tab.classList.add("active");
    document.getElementById(tab.dataset.tab).classList.add("active");
  });
});

function formatError(text) {
  return text.replace(/\n/g, "<br>");
}


// === Advanced Scrapers Logic ===
const scraperTools = {
  tiktok: {
    name: "TikTok Scraper",
    endpoint: "/api/scraper/tiktok",
    fields: [
      { name: "query", label: "Video URL / Username / Hashtag", type: "text", required: true },
      {
        name: "type", label: "Scrape Type", type: "select", options: [
          { value: "video", label: "Video Data" },
          { value: "user", label: "User Profile" },
          { value: "hashtag", label: "Hashtag Info" }
        ]
      }
    ]
  },
  instagram: {
    name: "Instagram Scraper",
    endpoint: "/api/scraper/instagram",
    fields: [
      { name: "query", label: "Post URL / Username / Hashtag", type: "text", required: true },
      {
        name: "type", label: "Scrape Type", type: "select", options: [
          { value: "post", label: "Post Data" },
          { value: "profile", label: "User Profile" },
          { value: "hashtag", label: "Hashtag Info" }
        ]
      }
    ]
  },
  facebook: {
    name: "Facebook Scraper",
    endpoint: "/api/scraper/facebook",
    fields: [
      { name: "query", label: "Post URL / Page ID / Video URL", type: "text", required: true },
      {
        name: "type", label: "Scrape Type", type: "select", options: [
          { value: "post", label: "Post Data" },
          { value: "page", label: "Page Posts" },
          { value: "video", label: "Video Data" }
        ]
      }
    ]
  },
  twitter: {
    name: "Twitter/X Scraper",
    endpoint: "/api/scraper/twitter",
    fields: [
      { name: "query", label: "Tweet URL / Username / Search Query", type: "text", required: true },
      {
        name: "type", label: "Scrape Type", type: "select", options: [
          { value: "tweet", label: "Tweet Data" },
          { value: "profile", label: "User Profile" },
          { value: "search", label: "Search Tweets" }
        ]
      }
    ]
  },
  reddit: {
    name: "Reddit Scraper",
    endpoint: "/api/scraper/reddit",
    fields: [
      { name: "query", label: "URL / Subreddit / Username / Query", type: "text", required: true },
      {
        name: "type", label: "Scrape Type", type: "select", options: [
          { value: "post", label: "Post Data" },
          { value: "subreddit", label: "Subreddit Posts" },
          { value: "user", label: "User Posts" },
          { value: "search", label: "Search Reddit" }
        ]
      }
    ]
  },
  linkedin: {
    name: "LinkedIn Scraper",
    endpoint: "/api/scraper/linkedin",
    fields: [
      { name: "url", label: "Profile URL", type: "url", required: true },
      { name: "extract_email", label: "Try to Predict Work Email", type: "checkbox" }
    ]
  },
  "google-maps": {
    name: "Google Maps Scraper",
    endpoint: "/api/scraper/google-maps",
    fields: [
      { name: "query", label: "Search Query (e.g. Restaurants)", type: "text", required: true },
      { name: "location", label: "Location (e.g. New York, NY)", type: "text", required: false }
    ]
  },
  ecommerce: {
    name: "E-commerce Scraper",
    endpoint: "/api/scraper/ecommerce",
    fields: [
      { name: "url", label: "Product URL (Amazon, eBay, Shopify, etc.)", type: "url", required: true }
    ]
  },
  "facebook-ads": {
    name: "Facebook Ads Scraper",
    endpoint: "/api/scraper/facebook-ads",
    fields: [
      { name: "query", label: "Search Query or Page ID", type: "text", required: true },
      {
        name: "type", label: "Type", type: "select", options: [
          { value: "search", label: "Search Ads" },
          { value: "page", label: "Page Ads" }
        ]
      },
      { name: "country", label: "Country Code", type: "text", value: "US", required: true }
    ]
  },
  email: {
    name: "Email Verifier",
    endpoint: "/api/scraper/email-verifier",
    fields: [
      { name: "email", label: "Email Address", type: "email", required: true },
      { name: "check_smtp", label: "Check SMTP (Slower)", type: "checkbox" }
    ]
  },
  "website-crawler": {
    name: "Website Content Crawler",
    endpoint: "/api/scraper/website",
    fields: [
      { name: "url", label: "Start URL", type: "url", required: true },
      { name: "max_depth", label: "Max Depth", type: "number", value: 2, required: true },
      { name: "max_pages", label: "Max Pages", type: "number", value: 10, required: true }
    ]
  }
};

let currentScraperTool = "tiktok";

function renderScraperForm(toolKey) {
  const container = document.getElementById("scraper-dynamic-form");
  const tool = scraperTools[toolKey];
  if (!tool) return;

  let html = `<h3 style="margin-bottom:1rem;color:var(--accent)">${tool.name}</h3><form id="adv-scraper-form-inner">`;

  tool.fields.forEach(field => {
    if (field.type === "select") {
      html += `
         <div class="field">
           <label>${field.label}</label>
           <select name="${field.name}" id="field-${field.name}">
             ${field.options.map(o => `<option value="${o.value}">${o.label}</option>`).join("")}
           </select>
         </div>
       `;
    } else if (field.type === "checkbox") {
      html += `
         <div class="field checkbox">
           <label><input type="checkbox" name="${field.name}" id="field-${field.name}"> ${field.label}</label>
         </div>
       `;
    } else {
      html += `
         <div class="field">
           <label>${field.label}</label>
           <input type="${field.type}" name="${field.name}" id="field-${field.name}" ${field.required ? 'required' : ''} value="${field.value || ''}">
         </div>
       `;
    }
  });

  html += `<button type="submit" class="btn primary" style="width:100%;margin-top:1rem">Run Scraper</button></form>`;
  container.innerHTML = html;

  document.getElementById("adv-scraper-form-inner").addEventListener("submit", handleScraperSubmit);
}

document.querySelectorAll(".scraper-tool-card").forEach(card => {
  card.addEventListener("click", () => {
    document.querySelectorAll(".scraper-tool-card").forEach(c => c.classList.remove("active"));
    card.classList.add("active");
    currentScraperTool = card.dataset.tool;
    renderScraperForm(currentScraperTool);
  });
});

async function handleScraperSubmit(e) {
  e.preventDefault();
  const tool = scraperTools[currentScraperTool];
  const statusEl = document.getElementById("adv-scraper-status");
  const resultEl = document.getElementById("adv-scraper-result");

  // Gather Data
  const formData = {};
  tool.fields.forEach(field => {
    const el = document.getElementById(`field-${field.name}`);
    if (field.type === "checkbox") {
      formData[field.name] = el.checked;
    } else {
      formData[field.name] = el.value;
    }
  });

  statusEl.classList.remove("hidden");
  statusEl.className = "status loading";
  statusEl.textContent = "Scraping data...";
  resultEl.classList.add("hidden");

  try {
    const res = await fetch(`${API_BASE}${tool.endpoint}`, {
      method: "POST",
      headers: { ...getAuthHeaders(), "Content-Type": "application/json" },
      body: JSON.stringify(formData)
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Scraping failed");

    statusEl.className = "status success";
    statusEl.textContent = "Data scraped successfully!";

    resultEl.classList.remove("hidden");
    resultEl.innerHTML = `
      <div style="background:#000; padding:1rem; border-radius:8px; overflow:auto; max-height:400px; border:1px solid var(--border)">
        <pre style="color:#d1d5db; font-size:0.85rem">${JSON.stringify(data, null, 2)}</pre>
      </div>
      <button class="btn" style="margin-top:0.5rem; width:100%" onclick="copyToClipboard(this)">Copy JSON</button>
    `;

    // Store data for copy
    resultEl.dataset.json = JSON.stringify(data, null, 2);

  } catch (err) {
    statusEl.className = "status error";
    statusEl.textContent = err.message;
  }
}

window.copyToClipboard = function (btn) {
  const json = document.getElementById("adv-scraper-result").dataset.json;
  navigator.clipboard.writeText(json);
  const old = btn.textContent;
  btn.textContent = "Copied!";
  setTimeout(() => btn.textContent = old, 2000);
};

// Initial Render
renderScraperForm(currentScraperTool);


// === Video Downloader (Existing Logic Adapted) ===
const fetchQualityBtn = document.getElementById("fetch-quality-btn");
const downloadBtn = document.getElementById("download-btn");

if (fetchQualityBtn) {
  fetchQualityBtn.addEventListener("click", async () => {
    const url = document.getElementById("download-url").value.trim();
    const status = document.getElementById("download-status");

    if (!url) { status.className = "status error"; status.textContent = "Enter URL"; status.classList.remove("hidden"); return; }

    status.className = "status loading"; status.textContent = "Fetching formats..."; status.classList.remove("hidden");

    try {
      const res = await fetch(`${API_BASE}/api/formats`, {
        method: "POST", headers: { ...getAuthHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify({ url, browser: document.getElementById("download-browser").value })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);

      const select = document.getElementById("download-quality");
      select.innerHTML = (data.formats || []).map(f => `<option value="${f.id}">${f.label}</option>`).join("");

      const preview = document.getElementById("video-preview");
      if (data.info?.thumbnail) {
        preview.innerHTML = `<img src="${data.info.thumbnail}" style="max-width:100%;border-radius:8px">`;
      }

      document.getElementById("quality-step").classList.remove("hidden");
      status.classList.add("hidden");
    } catch (e) {
      status.className = "status error"; status.textContent = e.message;
    }
  });
}

if (downloadBtn) {
  downloadBtn.addEventListener("click", async () => {
    const url = document.getElementById("download-url").value;
    const format_id = document.getElementById("download-quality").value;
    const status = document.getElementById("download-status");

    status.className = "status loading"; status.textContent = "Starting download..."; status.classList.remove("hidden");

    try {
      const res = await fetch(`${API_BASE}/api/download`, {
        method: "POST", headers: { ...getAuthHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify({
          url, format_id,
          audio_only: document.getElementById("download-audio").checked,
          simple_mode: document.getElementById("download-simple").checked,
          browser: document.getElementById("download-browser").value
        })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);

      pollDownload(data.task_id);
    } catch (e) {
      status.className = "status error"; status.textContent = e.message;
    }
  });
}

function pollDownload(taskId) {
  const status = document.getElementById("download-status");
  const result = document.getElementById("download-result");

  const interval = setInterval(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/download/status/${taskId}`, { headers: getAuthHeaders() });
      const data = await res.json();

      if (data.status === "completed") {
        clearInterval(interval);
        status.className = "status success"; status.textContent = "Download Complete";
        result.classList.remove("hidden");
        result.innerHTML = `<a href="${API_BASE}/api/download/file/${taskId}?api_key=${userApiKey}" class="btn primary" download>Download File</a>`;
      } else if (data.status === "failed") {
        clearInterval(interval);
        status.className = "status error"; status.textContent = data.error;
      } else {
        status.textContent = data.message || "Downloading...";
      }
    } catch { clearInterval(interval); }
  }, 1000);
}

// === Other Tools (Simplified for brevity but functional) ===
// Metadata
const metaBtn = document.getElementById("metadata-btn");
if (metaBtn) {
  document.getElementById("metadata-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const url = document.getElementById("metadata-url").value;
    const status = document.getElementById("metadata-status");
    const result = document.getElementById("metadata-result");

    status.className = "status loading"; status.textContent = "Fetching..."; status.classList.remove("hidden"); result.classList.add("hidden");

    try {
      const res = await fetch(`${API_BASE}/api/metadata`, {
        method: "POST", headers: { ...getAuthHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify({ url, browser: document.getElementById("metadata-browser").value })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);

      status.classList.add("hidden");
      result.classList.remove("hidden");
      result.innerHTML = `<pre style="white-space:pre-wrap;font-size:0.8rem">${JSON.stringify(data, null, 2)}</pre>`; // Simple dump for now or reuse formatMetadata from before
    } catch (err) {
      status.className = "status error"; status.textContent = err.message;
    }
  });
}

// Background
const bgBtn = document.getElementById("background-btn");
if (bgBtn) {
  document.getElementById("background-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const file = document.getElementById("background-file").files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append("file", file);
    formData.append("model", document.getElementById("background-model").value);
    formData.append("enhance", document.getElementById("background-enhance").checked);

    const status = document.getElementById("background-status");
    status.className = "status loading"; status.textContent = "Processing..."; status.classList.remove("hidden");

    try {
      const res = await fetch(`${API_BASE}/api/remove-background`, {
        method: "POST", headers: getAuthHeaders(), body: formData
      });
      if (!res.ok) throw new Error("Failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);

      status.className = "status success"; status.textContent = "Done";
      const result = document.getElementById("background-result");
      result.classList.remove("hidden");
      result.innerHTML = `<img src="${url}" style="max-width:100%"><br><a href="${url}" download="nobg.png" class="btn primary" style="margin-top:1rem">Download</a>`;
    } catch (e) {
      status.className = "status error"; status.textContent = e.message;
    }
  });
}
