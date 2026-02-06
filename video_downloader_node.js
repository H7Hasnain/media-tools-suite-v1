#!/usr/bin/env node
/**
 * Node.js Social Video Downloader
 * YouTube: ytdl-core
 * TikTok: tiktok-scraper (getVideoMeta + download)
 * Facebook / Instagram: use Python video_downloader.py or install platform-specific npm packages
 */

const fs = require("fs");
const path = require("path");
const { createWriteStream } = require("fs");
const { pipeline } = require("stream");
const { promisify } = require("util");
const pipelineAsync = promisify(pipeline);

function isYouTube(url) {
  return /youtube\.com|youtu\.be/i.test(url);
}
function isFacebook(url) {
  return /facebook\.com|fb\.com|fb\.watch/i.test(url);
}
function isTikTok(url) {
  return /tiktok\.com|vm\.tiktok\.com/i.test(url);
}
function isInstagram(url) {
  return /instagram\.com|instagr\.am/i.test(url);
}

function ensureDir(dir) {
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
}

// --- YouTube (ytdl-core) ---
async function downloadYouTube(url, outputDir) {
  const ytdl = require("ytdl-core");
  return new Promise((resolve, reject) => {
    try {
      const stream = ytdl(url, { filter: "audioandvideo", quality: "highest" });
      const filename = `youtube_${Date.now()}.mp4`;
      const outPath = path.join(outputDir, filename);
      const writeStream = createWriteStream(outPath);
      pipeline(stream, writeStream, (err) => {
        if (err) reject(err);
        else resolve(outPath);
      });
    } catch (e) {
      reject(e);
    }
  });
}

// --- TikTok (tiktok-scraper) ---
async function downloadTikTok(url, outputDir) {
  const TikTokScraper = require("tiktok-scraper");
  const axios = require("axios");
  const meta = await TikTokScraper.getVideoMeta(url);
  const videoUrl = meta?.collector?.[0]?.videoUrl || meta?.collector?.[0]?.videoUrlNoWaterMark;
  if (!videoUrl) throw new Error("Could not get TikTok video URL");
  const headers = meta.headers || {
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    referer: "https://www.tiktok.com/",
  };
  const res = await axios({ method: "GET", url: videoUrl, responseType: "stream", headers });
  const filename = `tiktok_${Date.now()}.mp4`;
  const outPath = path.join(outputDir, filename);
  await pipelineAsync(res.data, createWriteStream(outPath));
  return outPath;
}

// --- Facebook: optional fb-video-downloader (if installed) or fallback ---
async function downloadFacebook(url, outputDir) {
  try {
    const fb = require("fb-video-downloader");
    const result = await fb(url);
    if (result && result.hd && result.hd.url) {
      const axios = require("axios");
      const outPath = path.join(outputDir, `facebook_${Date.now()}.mp4`);
      const res = await axios({ method: "GET", url: result.hd.url, responseType: "stream" });
      await pipelineAsync(res.data, createWriteStream(outPath));
      return outPath;
    }
    if (result && result.sd && result.sd.url) {
      const axios = require("axios");
      const outPath = path.join(outputDir, `facebook_${Date.now()}.mp4`);
      const res = await axios({ method: "GET", url: result.sd.url, responseType: "stream" });
      await pipelineAsync(res.data, createWriteStream(outPath));
      return outPath;
    }
  } catch (e) {
    if (e.code !== "MODULE_NOT_FOUND") throw e;
  }
  throw new Error(
    "Facebook: install npm package fb-video-downloader, or use Python: python video_downloader.py <url>"
  );
}

// --- Instagram: optional instagram-scraper (if installed) ---
async function downloadInstagram(url, outputDir) {
  try {
    const InstagramScraper = require("instagram-scraper");
    const media = await InstagramScraper.getMediaByUrl(url);
    const videoUrl = media?.video_url || media?.url;
    if (videoUrl) {
      const axios = require("axios");
      const outPath = path.join(outputDir, `instagram_${Date.now()}.mp4`);
      const res = await axios({ method: "GET", url: videoUrl, responseType: "stream" });
      await pipelineAsync(res.data, createWriteStream(outPath));
      return outPath;
    }
  } catch (e) {
    if (e.code !== "MODULE_NOT_FOUND") throw e;
  }
  throw new Error(
    "Instagram: install npm package instagram-scraper (or similar), or use Python: python video_downloader.py <url>"
  );
}

async function download(url, outputDir = "downloads") {
  ensureDir(outputDir);
  if (isYouTube(url)) return downloadYouTube(url, outputDir);
  if (isTikTok(url)) return downloadTikTok(url, outputDir);
  if (isFacebook(url)) return downloadFacebook(url, outputDir);
  if (isInstagram(url)) return downloadInstagram(url, outputDir);
  throw new Error("Unsupported URL. Use YouTube, Facebook, Instagram, or TikTok.");
}

// CLI
async function main() {
  const args = process.argv.slice(2);
  let outputDir = "downloads";
  const urls = [];
  for (let i = 0; i < args.length; i++) {
    if (args[i] === "-o" && args[i + 1]) {
      outputDir = args[i + 1];
      i++;
    } else if (!args[i].startsWith("-")) {
      urls.push(args[i]);
    }
  }
  if (urls.length === 0) {
    console.log("Usage: node video_downloader_node.js <url> [url2 ...] [-o output_dir]");
    console.log("  YouTube: ytdl-core");
    console.log("  TikTok: tiktok-scraper");
    console.log("  Facebook/Instagram: install fb-video-downloader / instagram-scraper or use Python.");
    process.exit(1);
  }
  let ok = 0;
  for (const url of urls) {
    try {
      const out = await download(url, outputDir);
      console.log("Downloaded:", out);
      ok++;
    } catch (e) {
      console.error("Error", url, e.message);
    }
  }
  console.log(`Done: ${ok}/${urls.length} downloaded`);
  process.exit(ok === urls.length ? 0 : 1);
}

if (require.main === module) main();
else module.exports = { download, isYouTube, isFacebook, isTikTok, isInstagram };
