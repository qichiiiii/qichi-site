#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qichi.online 文章后台

只监听内网（docker 网桥），外网由 Caddy 的 Basic Auth 把守。
- GET  /admin/            后台页面
- GET  /admin/api/list    文章列表
- GET  /admin/api/get     读取一篇
- POST /admin/api/save    保存（新建或更新）→ 重新构建并切版本
- POST /admin/api/delete  删除（移到 _trash）→ 重新构建并切版本
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import sys
import subprocess
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

SRC = Path.home() / "qichi-site-src"
POSTS = SRC / "content" / "posts"
ORDER_FILE = SRC / "content" / "order.json"
SITES = {
    "public": {
        "posts": POSTS,
        "order": ORDER_FILE,
        "media": SRC / "static" / "media",
        "media_url": "/assets/media",
        "prefix": "",
    },
    "private": {
        "posts": SRC / "content_hidden" / "posts",
        "order": SRC / "content_hidden" / "order.json",
        "media": SRC / "static_hidden" / "media",
        "media_url": "/qichiiiii/assets/media",
        "prefix": "/qichiiiii",
    },
}


def site_cfg(site: str) -> dict:
    return SITES["private"] if site == "private" else SITES["public"]
BASE = Path.home() / "blog" / "caddy" / "config" / "qichi-site"
RELEASES = BASE / "releases"
CURRENT = BASE / "current"
HOST, PORT = "172.20.0.1", 8787

CSRF = "qichi-admin-v1"
NL, CR = chr(10), chr(13)
def _find_ffmpeg() -> str | None:
    """优先用 imageio-ffmpeg 带的静态新版（系统自带的 4.4 有些编码解不了）。"""
    import glob
    cands = sorted(glob.glob(str(Path.home() / ".local/lib/python3*/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux*")))
    if cands:
        return cands[-1]
    return shutil.which("ffmpeg")


FFMPEG = _find_ffmpeg()
BUILD_LOCK = threading.Lock()

PAGE = """<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>文章后台 · qichi.online</title>
<style>
:root{--bg:#fff;--fg:#1e1b26;--muted:#6b6380;--line:#1e1b2614;--accent:#c2410c;--gold:#e8590c}
*{box-sizing:border-box}
body{margin:0;font:14px/1.7 system-ui,-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
     color:var(--fg);background:var(--bg)}
header{display:flex;align-items:center;justify-content:space-between;padding:14px 20px;border-bottom:1px solid var(--line)}
header b{font-weight:600;letter-spacing:.08em}
header .tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.sites{display:inline-flex;gap:6px;margin-right:4px}
.site-btn{font-size:12px;padding:5px 11px}
.site-btn.on{background:var(--accent);border-color:var(--accent);color:#fff}
.site-btn.on:hover{color:#fff}
main{display:grid;grid-template-columns:280px 1fr;min-height:calc(100vh - 53px)}
aside{border-right:1px solid var(--line);padding:12px;overflow:auto;max-height:calc(100vh - 53px)}
aside a{display:block;padding:9px 10px;border-radius:6px;color:inherit;text-decoration:none;font-size:13px}
aside a:hover{background:#1e1b2608}
aside a.on{background:#1e1b2606;outline:1px solid var(--line)}
aside .d{font:10px/1 ui-monospace,monospace;color:var(--muted);letter-spacing:.1em;margin-top:3px}
.listhead{font-size:11px;color:var(--muted);padding:2px 4px 8px;line-height:1.5}
.item{display:flex;align-items:center;gap:2px;border-radius:6px}
.item:hover{background:#1e1b2608}
.item.on{background:#1e1b2606;outline:1px solid var(--line)}
.item a{flex:1;min-width:0;padding:8px 4px;background:none;outline:none}
.item a:hover{background:none}
.item a.on{background:none;outline:none}
.grip{cursor:grab;color:#b3aac2;font-size:12px;padding:0 3px;user-select:none;letter-spacing:-2px;flex:none}
.grip:active{cursor:grabbing}
.item.dragging{opacity:.4}
.item.drop-before{box-shadow:0 -2px 0 var(--accent)}
.item.drop-after{box-shadow:0 2px 0 var(--accent)}
.ord{display:flex;flex-direction:row;gap:2px;flex:none}
.ord button{border:0;background:none;padding:3px 5px;font-size:12px;line-height:1;color:#8b8398;border-radius:4px}
.ord button:hover:not(:disabled){color:var(--accent);background:#1e1b2608}
.ord button:disabled{opacity:.25;cursor:default}
section{padding:20px 22px;max-width:900px}
label{display:block;font-size:11px;letter-spacing:.1em;color:var(--muted);margin:0 0 5px}
input,textarea{width:100%;border:1px solid var(--line);border-radius:6px;padding:9px 11px;font:inherit;color:inherit;background:#fff}
.pad{display:flex;align-items:center;gap:10px;margin-bottom:8px}
.pad button{font-size:12px;padding:6px 12px}
.chk{display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--muted);cursor:pointer;letter-spacing:0}
.chk input{width:auto;margin:0}
#upstate{font-size:11px;color:var(--muted)}
label .hint{color:#a9a2b8;margin-left:8px;letter-spacing:0}
textarea{min-height:52vh;line-height:1.75;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:13px;resize:vertical}
.row{display:flex;gap:12px;margin-bottom:14px}
.row>div{flex:1}
button{border:1px solid var(--line);background:#fff;color:inherit;border-radius:6px;padding:8px 14px;font:inherit;cursor:pointer}
button:hover{border-color:var(--gold);color:var(--gold)}
button.primary{background:var(--accent);border-color:var(--accent);color:#fff}
button.primary:hover{background:#a3350a;color:#fff}
button.danger:hover{border-color:#c00;color:#c00}
.actions{display:flex;gap:10px;align-items:center;margin-top:16px}
#msg{font-size:12px;color:var(--muted)}
#msg.ok{color:#0a7a3d}#msg.err{color:#c00}
@media(max-width:760px){main{grid-template-columns:1fr}aside{border-right:0;border-bottom:1px solid var(--line);max-height:38vh}}
</style></head><body>
<header><b>文章后台</b>
  <span class="tools">
    <span class="sites">
      <button type="button" id="site-public" class="site-btn on" onclick="switchSite('public')">公开站</button>
      <button type="button" id="site-private" class="site-btn" onclick="switchSite('private')">隐藏站</button>
    </span>
    <input type="file" id="up" accept=".md,.markdown,text/markdown" hidden onchange="importFile(event)">
    <button onclick="document.getElementById('up').click()">⇪ 导入 .md</button>
    <button onclick="neu()">＋ 新建</button>
  </span>
</header>
<main>
  <aside id="list"></aside>
  <section>
    <div class="row">
      <div style="flex:2"><label>标题</label><input id="title" placeholder="文章标题"></div>
      <div><label>日期</label><input id="date" placeholder="2026-12-03"></div>
    </div>
    <div class="row">
      <div><label>URL 片段（英文/数字/连字符）</label><input id="slug" placeholder="power-topology"></div>
      <div><label>摘要（列表页显示）</label><input id="summary" placeholder="一句话"></div>
    </div>
    <label>正文（Markdown）<span class="hint">.md / 图片 / 音视频都可以直接拖进页面</span></label>
    <div class="pad">
      <input type="file" id="img" accept="image/png,image/jpeg,image/gif,image/webp,audio/*,video/mp4,video/webm,video/quicktime" hidden onchange="pickMedia(event)" multiple>
      <button type="button" onclick="document.getElementById('img').click()">＋ 图片 / 音频 / 视频</button>
      <label class="chk"><input type="checkbox" id="imgCompress" checked><span>压缩图片</span></label>
      <span id="upstate"></span>
    </div>
    <textarea id="body" placeholder="支持 $行内公式$、$$行间公式$$、表格、代码块"></textarea>
    <div class="actions">
      <button class="primary" onclick="save()">保存并发布</button>
      <button class="danger" onclick="del()">删除</button>
      <span id="msg"></span>
    </div>
  </section>
</main>
<script>
const CSRF = "%CSRF%";
const API = "/qichiiiii/admin/api";
let site = "public";
try { if (localStorage.getItem("qichi-admin-site") === "private") site = "private"; } catch (e) {}
let cur = null, posts = [];
const $ = id => document.getElementById(id);
const msg = (t, k) => { const m = $("msg"); m.textContent = t; m.className = k || ""; };

async function api(p, opt) {
  opt = opt || {};
  opt.headers = Object.assign({"X-Admin-Token": CSRF, "X-Site": site, "Content-Type": "application/json"}, opt.headers || {});
  const r = await fetch(p, opt);
  if (!r.ok) throw new Error((await r.text()) || r.status);
  return r.headers.get("content-type")?.includes("json") ? r.json() : r.text();
}

const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let dragFile = null, ordering = false;

function render() {
  if (!posts.length) { $("list").innerHTML = '<div class="d">还没有文章</div>'; return; }
  $("list").innerHTML = '<div class="listhead">文章顺序（拖 ≡ 或点 ↑↓ 调整，改动立即生效）</div>' + posts.map((p, i) =>
    `<div class="item ${cur === p.file ? "on" : ""}" data-f="${esc(p.file)}">
      <span class="grip" draggable="true" title="拖动调整顺序">≡</span>
      <a href="#" data-f="${esc(p.file)}">${esc(p.title)}<div class="d">${esc(p.date)} · ${esc(p.slug)}</div></a>
      <span class="ord">
        <button type="button" data-shift="-1" data-i="${i}" title="上移" ${i === 0 ? "disabled" : ""}>↑</button>
        <button type="button" data-shift="1" data-i="${i}" title="下移" ${i === posts.length - 1 ? "disabled" : ""}>↓</button>
      </span>
    </div>`
  ).join("");
  [...$("list").querySelectorAll("a")].forEach(a => a.onclick = e => { e.preventDefault(); open(a.dataset.f); });
  [...$("list").querySelectorAll(".ord button")].forEach(b => b.onclick = e => {
    e.preventDefault(); e.stopPropagation();
    shiftPost(Number(b.dataset.i), Number(b.dataset.shift));
  });
  [...$("list").querySelectorAll(".item")].forEach(el => {
    el.querySelector(".grip").addEventListener("dragstart", ev => {
      dragFile = el.dataset.f;
      ev.dataTransfer.effectAllowed = "move";
      try { ev.dataTransfer.setData("text/plain", dragFile); ev.dataTransfer.setDragImage(el, 16, 16); } catch (err) {}
      el.classList.add("dragging");
    });
    el.addEventListener("dragend", () => {
      dragFile = null;
      el.classList.remove("dragging");
      [...$("list").querySelectorAll(".item")].forEach(x => x.classList.remove("drop-before", "drop-after"));
    });
    el.addEventListener("dragover", ev => {
      if (!dragFile) return;
      ev.preventDefault(); ev.stopPropagation();
      ev.dataTransfer.dropEffect = "move";
      var r = el.getBoundingClientRect();
      var after = ev.clientY > r.top + r.height / 2;
      el.classList.toggle("drop-before", !after);
      el.classList.toggle("drop-after", after);
    });
    el.addEventListener("drop", ev => {
      if (!dragFile) return;
      ev.preventDefault(); ev.stopPropagation();
      var r = el.getBoundingClientRect();
      var after = ev.clientY > r.top + r.height / 2;
      var src = dragFile, dst = el.dataset.f;
      dragFile = null;
      movePost(src, dst, after);
    });
  });
}

function movePost(file, target, after) {
  if (file === target) return;
  var arr = posts.map(p => p.file);
  var i = arr.indexOf(file);
  if (i < 0) return;
  arr.splice(i, 1);
  var j = arr.indexOf(target);
  if (j < 0) return;
  arr.splice(after ? j + 1 : j, 0, file);
  saveOrder(arr);
}

function shiftPost(i, delta) {
  var j = i + delta;
  if (i < 0 || j < 0 || i >= posts.length || j >= posts.length) return;
  var arr = posts.map(p => p.file);
  var tmp = arr[i]; arr[i] = arr[j]; arr[j] = tmp;
  saveOrder(arr);
}

async function saveOrder(order) {
  if (ordering) return;
  ordering = true;
  msg("保存文章顺序中…");
  try {
    await api(API + "/order", {method: "POST", body: JSON.stringify({order: order})});
    await load();
    msg("文章顺序已更新并发布", "ok");
  } catch (e) {
    await load();
    msg("顺序保存失败：" + e.message, "err");
  } finally { ordering = false; }
}

async function load() { posts = await api(API + "/list"); render(); }

async function open(f) {
  const d = await api(API + "/get?file=" + encodeURIComponent(f));
  cur = d.file;
  $("title").value = d.title; $("date").value = d.date; $("slug").value = d.slug;
  $("summary").value = d.summary; $("body").value = d.body;
  render(); msg("已打开 " + d.file);
}

function neu() {
  cur = null;
  const t = new Date();
  $("title").value = ""; $("summary").value = ""; $("body").value = "";
  $("date").value = t.toISOString().slice(0, 10);
  $("slug").value = "";
  api(API + "/next-slug").then(function (d) { $("slug").value = d.slug; })
    .catch(function () {});
  render(); msg("新建：URL 默认按顺序排，想自己定就改");
  $("title").focus();
}

function insertAtCursor(text) {
  const t = $("body"), p = t.selectionStart || 0, e = t.selectionEnd || 0;
  t.value = t.value.slice(0, p) + text + t.value.slice(e);
  t.selectionStart = t.selectionEnd = p + text.length;
  t.focus();
}

async function rawUploadImage(file) {
  if (!/^image\/(png|jpeg|gif|webp)$/.test(file.type)) throw new Error("只支持 png / jpg / gif / webp");
  if (file.size > 8 * 1024 * 1024) throw new Error("图片超过 8MB");
  const data = await new Promise((res, rej) => {
    const fr = new FileReader();
    fr.onload = () => res(fr.result);
    fr.onerror = () => rej(new Error("读取失败"));
    fr.readAsDataURL(file);
  });
  const compress = document.getElementById("imgCompress") ? document.getElementById("imgCompress").checked : true;
  return await api(API + "/image", {method: "POST", body: JSON.stringify({name: file.name, data: data, compress: compress})});
}

async function uploadImage(file) {
  const r = await rawUploadImage(file);
  insertAtCursor(`![${file.name.replace(/\.[^.]+$/, "")}](${r.url})`);
  return r.url;
}

// ---- 导入 md 时，把里面引用的本地图片一并替换成线上地址 ----
var pendingImgs = [];          // 正文里还没替换的本地图片相对路径

function scanPending() {
  pendingImgs = [];
  var text = $("body").value;
  var re = /!\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g, m;
  while ((m = re.exec(text))) {
    var p = m[1];
    if (/^(?:https?:|data:|\/|#)/i.test(p)) continue;
    if (pendingImgs.indexOf(p) < 0) pendingImgs.push(p);
  }
  return pendingImgs.length;
}

function afterImport(name) {
  var n = scanPending();
  if (!n) { msg("已导入到编辑器：" + name + "，检查后点「保存并发布」", "ok"); return; }
  msg("已导入到编辑器：" + name + "；还有 " + n + " 张本地图片没替换——"
      + "把图片或整个 images 文件夹拖进页面（或点「＋ 图片 / 音频 / 视频」选中它们）：对得上的自动上传替换，其它文章的不匹配图片会自动跳过", "err");
}

// 上传图片并把正文里对应的相对路径换掉；对不上返回 false
async function tryResolveImage(file) {
  if (!pendingImgs.length) return false;
  var rel = file.relPath || file.webkitRelativePath || "", fname = file.name, ref = null;
  for (var i = 0; i < pendingImgs.length; i++) {
    var r = pendingImgs[i];
    if (rel && (rel === r || rel.slice(-(r.length + 1)) === "/" + r || r.slice(-(rel.length + 1)) === "/" + rel)) { ref = r; break; }
    if (r === fname || r.slice(-(fname.length + 1)) === "/" + fname || fname.slice(-(r.length + 1)) === "/" + r) { ref = r; break; }
  }
  if (!ref) return false;
  var j = await rawUploadImage(file);
  var ta = $("body");
  ta.value = ta.value.split(ref).join(j.url);
  pendingImgs = pendingImgs.filter(function (x) { return x !== ref; });
  return j;
}

// 递归读拖进来的文件夹（Chrome / Edge / Firefox 支持 webkitGetAsEntry）
function walkEntry(entry, prefix) {
  prefix = prefix || "";
  if (entry.isFile) {
    return new Promise(function (res) {
      entry.file(function (f) { f.relPath = prefix + f.name; res([f]); }, function () { res([]); });
    });
  }
  if (entry.isDirectory) {
    var reader = entry.createReader(), jobs = [];
    return new Promise(function (res) {
      (function more() {
        reader.readEntries(function (ents) {
          if (!ents.length) {
            Promise.all(jobs).then(function (arrs) { res([].concat.apply([], arrs)); });
            return;
          }
          ents.forEach(function (e) { jobs.push(walkEntry(e, prefix + entry.name + "/")); });
          more();
        }, function () { res([]); });
      })();
    });
  }
  return Promise.resolve([]);
}

async function droppedFiles(ev) {
  var dt = ev.dataTransfer;
  if (!dt) return [];
  var items = dt.items, entries = [];
  if (items && items.length && items[0].webkitGetAsEntry) {
    for (var i = 0; i < items.length; i++) {
      var e = items[i].webkitGetAsEntry && items[i].webkitGetAsEntry();
      if (e) entries.push(e);
    }
  }
  if (entries.length) {
    var arrs = await Promise.all(entries.map(function (e) { return walkEntry(e, ""); }));
    var list = [].concat.apply([], arrs);
    if (list.length) return list;
  }
  return [...(dt.files || [])];
}

function mediaSnippet(url, file) {
  var kind = (file.type || "").split("/")[0];
  if (kind === "audio") return `<audio controls preload="metadata" src="${url}"></audio>`;
  if (kind === "video") return `<video controls playsinline preload="metadata" src="${url}"></video>`;
  return `![${file.name.replace(/\.[^.]+$/, "")}](${url})`;
}

async function uploadFile(file) {
  var kind = (file.type || "").split("/")[0];
  if (kind === "image") {                       // 图片走 base64，和粘贴共用一条路
    return await uploadImage(file);
  }
  var r = await fetch(API + "/media", {
    method: "POST",
    headers: {"X-Admin-Token": CSRF, "X-Site": site, "Content-Type": file.type, "X-File-Name": encodeURIComponent(file.name)},
    body: file
  });
  if (!r.ok) throw new Error((await r.text()) || r.status);
  var j = await r.json();
  insertAtCursor(mediaSnippet(j.url, file));
  return j;
}

function humanSize(n) {
  if (!n) return "0";
  if (n < 1024) return n + "B";
  if (n < 1024 * 1024) return Math.round(n / 1024) + "KB";
  return (n / 1024 / 1024).toFixed(1) + "MB";
}

async function pickMedia(ev) {
  var files = [...ev.target.files];
  ev.target.value = "";
  var skipped = [];
  for (var i = 0; i < files.length; i++) {
    var f = files[i];
    var kind = (f.type || "").split("/")[0];
    var wait = kind === "image" ? "" : "（服务器转码压缩中，大文件可能要几分钟）";
    $("upstate").textContent = "上传中 " + humanSize(f.size) + " " + wait;
    try {
      if (kind === "image" && pendingImgs.length) {
        // 正文还有待替换的本地图：这张是给别的文章的就跳过，不往正文里插
        var rj = await tryResolveImage(f);
        if (rj) { $("upstate").textContent = "图片已替换 ✓  " + humanSize(rj.before || f.size) + (rj.after ? " → " + humanSize(rj.after) : ""); continue; }
        skipped.push(f.name);
        continue;
      }
      var j = await uploadFile(f);
      var t = "已插入 ✓";
      if (j && j.before) {
        t += "  " + humanSize(j.before);
        if (j.after) t += " → " + humanSize(j.after);
      }
      if (j && j.warn) t += "  （" + j.warn + "）";
      $("upstate").textContent = t;
    } catch (e) { $("upstate").textContent = "失败：" + e.message; break; }
  }
  if (skipped.length) {
    msg("已跳过 " + skipped.length + " 张不是这篇引用的图片（" + skipped.join("、") + "）；还差 " + pendingImgs.length + " 张", "err");
  }
  setTimeout(function () { $("upstate").textContent = ""; }, 6000);
}

// 粘贴图片
$("body").addEventListener("paste", async function (ev) {
  const item = [...(ev.clipboardData?.items || [])].find(i => i.type.startsWith("image/"));
  if (!item) return;
  ev.preventDefault();
  $("upstate").textContent = "上传中…";
  try { await uploadImage(item.getAsFile()); $("upstate").textContent = "已插入 ✓"; }
  catch (e) { $("upstate").textContent = "失败：" + e.message; }
});

$("body").addEventListener("dragover", function (ev) { ev.preventDefault(); });

async function save() {
  if (pendingImgs.length && !confirm("还有 " + pendingImgs.length + " 张本地图片没替换（页面上会显示不出来），仍要保存发布吗？")) return;
  msg("保存中…");
  try {
    const d = await api(API + "/save", {method: "POST", body: JSON.stringify({
      file: cur, title: $("title").value, date: $("date").value, slug: $("slug").value,
      summary: $("summary").value, body: $("body").value
    })});
    cur = d.file; await load(); await open(cur);
    msg("已保存并发布 · " + d.url, "ok");
  } catch (e) { msg("失败：" + e.message, "err"); }
}

async function del() {
  if (!cur) return msg("先选一篇文章", "err");
  if (!confirm("删除《" + $("title").value + "》？会从线上撤下（文件移到 _trash）")) return;
  try {
    var r = await api(API + "/delete", {method: "POST", body: JSON.stringify({file: cur})});
    cur = null; $("title").value = $("slug").value = $("summary").value = $("body").value = "";
    await load();
    var extra = (r && r.media_removed && r.media_removed.length) ? ("，顺带清掉 " + r.media_removed.length + " 个没人引用的附件") : "";
    msg("已删除" + extra, "ok");
  } catch (e) { msg("失败：" + e.message, "err"); }
}

function parseMd(text) {
  const NL = String.fromCharCode(10), CR = String.fromCharCode(13);
  const meta = {};
  const t = text.split(CR).join("");          // 统一成 LF，避免 CRLF 干扰
  let body = t;
  if (t.slice(0, 3) === "---") {
    const end = t.indexOf(NL + "---", 3);
    if (end > 0) {
      t.slice(3, end).split(NL).forEach(function (line) {
        const i = line.indexOf(":");
        if (i > 0) meta[line.slice(0, i).trim()] = line.slice(i + 1).trim();
      });
      body = t.slice(end + 4).replace(/^\s+/, "");
    }
  }
  return {meta: meta, body: body};
}

async function importMd(file) {
  const text = await file.text();
  const {meta, body} = parseMd(text);
  const d = await api(API + "/next-slug").catch(function () { return {slug: ""}; });
  cur = null;                                   // 当作新文章，点保存才发布
  $("title").value = meta.title || file.name.replace(/\.[^.]+$/, "");
  $("date").value = meta.date || new Date().toISOString().slice(0, 10);
  $("summary").value = meta.summary || "";
  $("body").value = body;
  $("slug").value = d.slug || "";
  render();
  afterImport(file.name);
}

async function importFile(ev) {
  const files = [...ev.target.files];
  ev.target.value = "";
  if (!files.length) return;
  if (files.length > 1) msg("一次只能导入一个 md，已取第一个", "");
  await importMd(files[0]);
}

document.addEventListener("dragover", function (ev) { ev.preventDefault(); });
document.addEventListener("drop", async function (ev) {
  ev.preventDefault();
  var files = await droppedFiles(ev);
  if (!files.length) return;
  var isMdName = function (f) { return /\.(md|markdown)$/i.test(f.name); };
  files.sort(function (a, b) { return (isMdName(b) ? 1 : 0) - (isMdName(a) ? 1 : 0); });  // md 先处理
  var skipped = [];
  for (var i = 0; i < files.length; i++) {
    var f = files[i];
    if (isMdName(f) || f.type === "text/markdown") { $("upstate").textContent = "导入中…"; await importMd(f); continue; }
    if (/^image\//.test(f.type || "") && pendingImgs.length) {
      try {
        var rj = await tryResolveImage(f);
        if (rj) { $("upstate").textContent = "图片已替换 ✓（还剩 " + pendingImgs.length + " 张本地图片）"; continue; }
        skipped.push(f.name);                    // 不是这篇引用的，直接跳过
        continue;
      } catch (e) { $("upstate").textContent = "失败：" + e.message; continue; }
    }
    if (/^(image|audio|video)\//.test(f.type || "")) {
      $("upstate").textContent = "上传中…";
      try { await uploadFile(f); $("upstate").textContent = "已插入 ✓"; }
      catch (e) { $("upstate").textContent = "失败：" + e.message; }
    }
  }
  if (skipped.length) msg("已跳过 " + skipped.length + " 张不是这篇引用的图片（" + skipped.join("、") + "）；还差 " + pendingImgs.length + " 张", "err");
  else if (pendingImgs.length) $("upstate").textContent = "还剩 " + pendingImgs.length + " 张本地图片未替换";
});

function paintSite() {
  ["public", "private"].forEach(function (k) {
    var b = document.getElementById("site-" + k);
    if (b) b.classList.toggle("on", site === k);
  });
}
async function switchSite(s) {
  if (s === site) return;
  site = s;
  try { localStorage.setItem("qichi-admin-site", s); } catch (e) {}
  paintSite();
  cur = null;
  $("title").value = $("slug").value = $("summary").value = $("body").value = "";
  await load();
  if (posts[0]) open(posts[0].file); else render();
  msg("已切换到" + (s === "private" ? "隐藏站（/qichiiiii/）" : "公开站"), "ok");
}
paintSite();
load().then(() => { if (posts[0]) open(posts[0].file); });
</script>
</body></html>
"""


def parse_md(text: str) -> tuple[dict, str]:
    """拆 front-matter，返回 (meta, 正文)。文件里没有 front-matter 也能用。"""
    meta, body = {}, text
    if text.startswith("---"):
        end = text.find(NL + "---", 3)
        if end > 0:
            for line in text[3:end].strip().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip().strip('"').strip("'")
            body = text[end + 4:].lstrip(NL)
    return meta, body


def optimize_image(src: Path) -> tuple[Path, dict]:
    """等比缩到 1600px 宽以内并重新编码；动图/失败则原样保留。"""
    try:
        from PIL import Image
    except ImportError:
        return src, {"warn": "服务器未装 Pillow，图片未压缩"}
    before = src.stat().st_size
    try:
        im = Image.open(src)
        if getattr(im, "is_animated", False):
            return src, {}                      # GIF 动图不动它
        im.load()
        w, h = im.size
        if w > 1600:
            im = im.resize((1600, max(1, round(h * 1600 / w))), Image.LANCZOS)
        alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
        ext = ".webp" if alpha else ".jpg"
        out = src.with_name(src.stem + ".opt" + ext)
        if alpha:
            im.save(out, "WEBP", quality=88, method=4)
        else:
            im.convert("RGB").save(out, "JPEG", quality=82, optimize=True, progressive=True)
        if out.stat().st_size >= before:
            out.unlink(missing_ok=True)
            return src, {"after": before}
        final = src.with_suffix(ext)
        src.unlink(missing_ok=True)
        out.replace(final)
        return final, {"after": final.stat().st_size}
    except Exception:
        return src, {"warn": "图片压缩失败，保留原图"}


def media_refs(text: str) -> set[str]:
    return set(re.findall(r"/assets/media/([A-Za-z0-9._-]+)", text))


def drop_media(refs: set[str], cfg: dict) -> list[str]:
    """真删：把「被删文章引用过、且没有别的文章再引用」的附件直接 unlink。"""
    if not refs:
        return []
    used: set[str] = set()
    for q in cfg["posts"].glob("*.md"):
        used |= media_refs(q.read_text(encoding="utf-8"))
    media = cfg["media"]
    removed = []
    for name in sorted(refs - used):
        f = media / name
        if f.is_file():
            size = f.stat().st_size
            f.unlink()
            removed.append(f"{name} ({size} 字节)")
    return removed


def transcode(src: Path, kind: str) -> tuple[Path, dict]:
    """上传后压缩：视频转 720p H.264、音频转 128k mp3。失败就保留原文件。"""
    if not FFMPEG:
        return src, {}
    final = src.with_suffix(".mp4" if kind == "video" else ".mp3")
    tmp = src.with_name(src.stem + ".tmp" + final.suffix)   # 不能和输入同路径，否则 ffmpeg 直接报错
    if kind == "video":
        cmd = [FFMPEG, "-y", "-v", "error", "-ignore_unknown", "-i", str(src),
               "-map", "0:v:0", "-map", "0:a:0?", "-sn", "-dn",
               "-vf", "scale='min(1280,iw)':-2",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
               "-maxrate", "1500k", "-bufsize", "3000k",
               "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "96k", "-ac", "2",
               "-movflags", "+faststart", str(tmp)]
    else:
        cmd = [FFMPEG, "-y", "-v", "error", "-i", str(src),
               "-vn", "-c:a", "libmp3lame", "-b:a", "128k", str(tmp)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=2400)
    except subprocess.TimeoutExpired:
        tmp.unlink(missing_ok=True)
        return src, {"warn": "压缩超时，保留原文件"}
    if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
        err = (r.stderr or "").strip().splitlines()
        tmp.unlink(missing_ok=True)
        return src, {"warn": "压缩失败，保留原文件", "err": err[-1] if err else ""}
    after = tmp.stat().st_size
    src.unlink(missing_ok=True)
    tmp.replace(final)
    return final, {"after": after}


def next_slug(posts: Path) -> str:
    """没手填 URL 时按顺序往后排：已有 1/2/3 就给 4。"""
    nums = []
    for q in posts.glob("*.md"):
        m = read_post(q)
        sl = m.get("slug", "")
        if sl.isdigit():
            nums.append(int(sl))
    return str(max(nums) + 1) if nums else str(len(list(posts.glob("*.md"))) + 1)


def read_post(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    meta, body = {}, text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            for line in text[3:end].strip().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            body = text[end + 4:].lstrip("\n")
    return {
        "file": path.name,
        "title": meta.get("title", path.stem),
        "slug": meta.get("slug", path.stem),
        "date": meta.get("date", ""),
        "summary": meta.get("summary", ""),
        "body": body,
    }


def read_order(order_file: Path) -> list[str]:
    try:
        data = json.loads(order_file.read_text(encoding="utf-8"))
        return [str(x) for x in data] if isinstance(data, list) else []
    except Exception:
        return []


def write_order(order_file: Path, names: list[str]) -> None:
    order_file.parent.mkdir(parents=True, exist_ok=True)
    order_file.write_text(json.dumps(names, ensure_ascii=False, indent=1) + NL, encoding="utf-8")


def ordered_posts(posts: Path, order_file: Path) -> list[tuple[Path, dict]]:
    """与 build.py 相同：默认日期倒序；order.json 里有的按它的顺序排，其余接在后面。"""
    entries = [(p, read_post(p)) for p in sorted(posts.glob("*.md"))]
    entries.sort(key=lambda x: x[1].get("date", ""), reverse=True)
    order = read_order(order_file)
    if order:
        rank = {name: i for i, name in enumerate(order)}
        entries.sort(key=lambda x: rank.get(x[0].name, len(order)))
    return entries


def rebuild() -> str:
    """构建 + 切版本，返回新版本号。失败抛异常，线上保持旧版本。"""
    with BUILD_LOCK:
        r = subprocess.run(["python3", "build.py"], cwd=SRC, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("构建失败：" + (r.stderr or r.stdout)[-400:])
        ver = datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = RELEASES / ver
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(SRC / "out", dest)
        tmp = BASE / ".current.tmp"
        if tmp.exists() or tmp.is_symlink():
            tmp.unlink()
        os.symlink(f"releases/{ver}", tmp)
        os.replace(tmp, CURRENT)
        # 只保留最近 8 个版本
        old = sorted(p for p in RELEASES.iterdir() if p.is_dir() and p.name != ver)
        for p in old[:-7]:
            shutil.rmtree(p, ignore_errors=True)
        return ver


class Handler(BaseHTTPRequestHandler):
    server_version = "qichi-admin"

    def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data) -> None:
        self._send(200, json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def _err(self, code: int, text: str) -> None:
        self._send(code, text.encode("utf-8"), "text/plain; charset=utf-8")

    def log_message(self, fmt, *args):  # 只记到 stderr，别刷屏
        pass

    def _site(self) -> dict:
        return site_cfg("private" if self.headers.get("X-Site") == "private" else "public")

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        if u.path in ("/admin", "/admin/"):
            self._send(200, PAGE.replace("%CSRF%", CSRF).encode("utf-8"), "text/html; charset=utf-8")
            return
        cfg = self._site()
        if u.path == "/admin/api/next-slug":
            self._json({"slug": next_slug(cfg["posts"])})
            return
        if u.path == "/admin/api/list":
            items = []
            for p, d in ordered_posts(cfg["posts"], cfg["order"]):
                items.append({k: d[k] for k in ("file", "title", "slug", "date")})
            self._json(items)
            return
        if u.path == "/admin/api/get":
            name = parse_qs(u.query).get("file", [""])[0]
            target = cfg["posts"] / name
            if not name.endswith(".md") or target.parent != cfg["posts"] or not target.exists():
                self._err(404, "没有这篇文章")
                return
            self._json(read_post(target))
            return
        self._err(404, "not found")

    def do_POST(self):  # noqa: N802
        if self.headers.get("X-Admin-Token") != CSRF:
            self._err(403, "forbidden")
            return
        u = urlparse(self.path)
        if u.path == "/admin/api/media":
            try:
                self._json(self.media_raw(self._site()))
            except Exception as e:
                self._err(500, str(e))
            return

        length = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            self._err(400, "bad json")
            return

        cfg = self._site()
        try:
            if u.path == "/admin/api/save":
                self._json(self.save(data, cfg))
            elif u.path == "/admin/api/delete":
                self._json(self.delete(data, cfg))
            elif u.path == "/admin/api/order":
                self._json(self.reorder(data, cfg))
            elif u.path == "/admin/api/image":
                self._json(self.image(data, cfg))
            else:
                self._err(404, "not found")
        except Exception as e:  # 任何失败都原样回给前端
            self._err(500, str(e))

    # ---- 业务 ----

    def save(self, d: dict, cfg: dict) -> dict:
        title = (d.get("title") or "").strip()
        slug = (d.get("slug") or "").strip().lower()
        date = (d.get("date") or "").strip() or datetime.now().strftime("%Y-%m-%d")
        summary = (d.get("summary") or "").strip()
        body = (d.get("body") or "").replace("\r\n", "\n")

        if not title:
            raise RuntimeError("标题不能为空")
        posts = cfg["posts"]
        if not slug:
            slug = next_slug(posts)
        if not re.fullmatch(r"[a-z0-9-]{1,60}", slug or ""):
            raise RuntimeError("URL 片段只能用英文小写、数字和连字符，最多 60 个字符")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            raise RuntimeError("日期格式应为 2026-12-03")

        name = f"{date}-{slug}.md"
        target = posts / name
        old = d.get("file")
        if old and old != name:
            oldp = posts / old
            if oldp.parent == posts and oldp.exists():
                oldp.unlink()
        if target.exists() and d.get("file") != name:
            raise RuntimeError(f"{name} 已存在，换个 URL 片段")

        target.write_text(
            f"---\ntitle: {title}\nslug: {slug}\ndate: {date}\nsummary: {summary}\n---\n\n{body.rstrip()}\n",
            encoding="utf-8",
        )
        # 改了 URL（文件名变了）但原来排过序：保留它的位置
        if old and old != name:
            order = read_order(cfg["order"])
            if old in order:
                write_order(cfg["order"], [name if x == old else x for x in order])
        rebuild()
        return {"file": name, "url": f"https://qichi.online{cfg['prefix']}/posts/{slug}/"}

    def reorder(self, d: dict, cfg: dict) -> dict:
        names = d.get("order")
        if not isinstance(names, list):
            raise RuntimeError("order 必须是文件名数组")
        posts = cfg["posts"]
        existing = {p.name for p in posts.glob("*.md")}
        clean = []
        for n in names:
            n = str(n)
            if n in existing and n not in clean:
                clean.append(n)
        for p in sorted(posts.glob("*.md")):
            if p.name not in clean:
                clean.append(p.name)
        write_order(cfg["order"], clean)
        ver = rebuild()
        return {"ok": True, "order": clean, "ver": ver}

    def media_raw(self, cfg: dict) -> dict:
        """音频/视频走这里：请求体就是文件本身，避免 base64 撑大 33%。"""
        types = {
            "image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp",
            "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/aac": "aac", "audio/ogg": "ogg",
            "audio/wav": "wav", "audio/x-wav": "wav", "audio/flac": "flac",
            "video/mp4": "mp4", "video/webm": "webm", "video/quicktime": "mov", "video/ogg": "ogv",
        }
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        ext = types.get(ctype)
        if not ext:
            raise RuntimeError("不支持的类型：" + (ctype or "未知"))
        length = int(self.headers.get("Content-Length") or 0)
        limit = (8 if ctype.startswith("image/") else 150) * 1024 * 1024
        if length <= 0:
            raise RuntimeError("空文件")
        if length > limit:
            raise RuntimeError(f"超过 {limit // 1024 // 1024}MB 上限")

        name = unquote(self.headers.get("X-File-Name") or "media")
        stem = re.sub(r"[^a-z0-9]+", "-", Path(name).stem.lower()).strip("-")[:30] or "media"
        fname = f"{datetime.now():%Y%m%d-%H%M%S}-{stem}.{ext}"
        media = cfg["media"]
        media.mkdir(parents=True, exist_ok=True)
        left = length
        with open(media / fname, "wb") as fh:
            while left > 0:
                chunk = self.rfile.read(min(65536, left))
                if not chunk:
                    break
                fh.write(chunk)
                left -= len(chunk)

        out = media / fname
        info = {"kind": ctype.split("/")[0], "before": out.stat().st_size}
        if FFMPEG and info["kind"] in ("audio", "video"):
            out, info2 = transcode(out, info["kind"])
            info.update(info2)
        info.update({"url": f"{cfg['media_url']}/{out.name}", "name": out.name})
        rebuild()
        return info

    def image(self, d: dict, cfg: dict) -> dict:
        name = (d.get("name") or "image.png").strip()
        data = d.get("data") or ""
        m = re.match(r"^data:image/(png|jpeg|gif|webp);base64,(.+)$", data, re.S)
        if not m:
            raise RuntimeError("只支持 png / jpg / gif / webp 图片")
        ext = {"jpeg": "jpg"}.get(m.group(1), m.group(1))
        raw = base64.b64decode(m.group(2), validate=False)
        if len(raw) > 8 * 1024 * 1024:
            raise RuntimeError("图片超过 8MB")
        stem = re.sub(r"[^a-z0-9]+", "-", Path(name).stem.lower()).strip("-")[:30] or "img"
        fname = f"{datetime.now():%Y%m%d-%H%M%S}-{stem}.{ext}"
        media = cfg["media"]
        media.mkdir(parents=True, exist_ok=True)
        out = media / fname
        out.write_bytes(raw)
        info = {"before": len(raw)}
        if d.get("compress", True):
            out, info2 = optimize_image(out)
            info.update(info2)
        info.update({"url": f"{cfg['media_url']}/{out.name}", "name": out.name})
        rebuild()
        return info

    def delete(self, d: dict, cfg: dict) -> dict:
        posts = cfg["posts"]
        name = d.get("file") or ""
        target = posts / name
        if not name.endswith(".md") or target.parent != posts or not target.exists():
            raise RuntimeError("没有这篇文章")
        refs = media_refs(target.read_text(encoding="utf-8"))
        target.unlink()
        order = read_order(cfg["order"])
        if name in order:
            write_order(cfg["order"], [x for x in order if x != name])
        removed = drop_media(refs, cfg)
        rebuild()
        return {"ok": True, "media_removed": removed}


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "publish":
        print(rebuild())
        raise SystemExit(0)
    (SRC / "content" / "posts").mkdir(parents=True, exist_ok=True)
    (SRC / "content_hidden" / "posts").mkdir(parents=True, exist_ok=True)
    (SRC / "static_hidden" / "media").mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"admin on http://{HOST}:{PORT}/qichiiiii/admin/", flush=True)
    srv.serve_forever()
