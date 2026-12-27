#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qichi.online 静态站构建脚本

用法（Windows）：
  "C:/Users/qichi/.workbuddy/binaries/python/envs/default/Scripts/python.exe" build.py

依赖：markdown（pip install markdown）
产物：out/ 目录，整目录传到服务器即可。
"""
from __future__ import annotations

import html
import json
import math
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

try:
    import markdown
except ImportError:
    sys.exit("缺少 markdown 包：pip install markdown")

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
SITE_TITLE = "QICHI"
SITE_DESC = "给日常留一个落点。记录文字、声音，以及偶然闪过的灵感。"
SITE_URL = "https://qichi.online"
AUTHOR = "陈起贤"

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


# ---------- 工具 ----------

def read_front_matter(text: str) -> tuple[dict, str]:
    meta: dict[str, str] = {}
    if not text.startswith("---"):
        return meta, text
    end = text.find("\n---", 3)
    if end < 0:
        return meta, text
    block = text[3:end].strip()
    body = text[end + 4:].lstrip("\n")
    for line in block.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        val = val.strip().strip('"').strip("'")
        meta[key.strip()] = val
    return meta, body


def _blank_before_list(text: str) -> str:
    """列表紧跟正文（中间没空行）时 Python-Markdown 会把整串当成一段文字；这里补一个空行。
    只处理顶格的 “- / * / +” 和 “1.” 行；缩进子列表、代码块内、表格/引用/公式后面的不动。"""
    out = []
    fence = False
    for line in text.split(chr(10)):
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        if not fence and out:
            prev = out[-1]
            is_item = re.match(r"^(?:[-*+]\s+\S|1\.\s+\S)", line)
            prev_ok = (prev.strip()
                       and not re.match(r"^\s", prev)
                       and not re.match(r"^(?:[-*+]\s|\d+\.\s|#|\||>|```|~~~|\$\$)", prev)
                       and not prev.rstrip().endswith("\\"))
            if is_item and prev_ok:
                out.append("")
        out.append(line)
    return chr(10).join(out)


def md_to_html(text: str) -> str:
    # tab_length=2：原文用 3 空格缩进子列表，默认 4 空格会把嵌套列表压成同一段
    return markdown.markdown(
        _blank_before_list(text),
        extensions=["extra", "tables", "fenced_code", "sane_lists"],
        output_format="html5",
        tab_length=2,
    )


def fill(template: str, mapping: dict[str, str]) -> str:
    for key, val in mapping.items():
        template = template.replace("{{" + key + "}}", val)
    return template


def fmt_date(d: str) -> str:
    """2026-12-01 -> 2026.12.01"""
    return d.replace("-", ".")


def rfc822(d: str) -> str:
    dt = datetime.strptime(d, "%Y-%m-%d")
    return f"{dt.day:02d} {MONTHS[dt.month - 1]} {dt.year} 09:00:00 +0800"


# ---------- 像素字标 ----------

GLYPHS = {
    "Q": ["01110", "11011", "11011", "11011", "11011", "01110", "00011"],
    "I": ["111", "010", "010", "010", "010", "010", "111"],
    "C": ["01111", "11000", "11000", "11000", "11000", "11000", "01111"],
    "H": ["11011", "11011", "11011", "11111", "11011", "11011", "11011"],
}
PALETTE_DAY = ["#ff6b6b", "#ffa94d", "#ffd43b", "#ff8787", "#f59f00"]
PALETTE_NIGHT = ["#d2b0f3", "#bca3e8", "#edb8e6", "#abaddf", "#efd18c"]


def build_wordmark(palette, inner: str, inner_a: float) -> str:
    """把 QICHI 五个字母画成像素 SVG：每个字格 3x3 子砖，跟站上动画同一套配色。"""
    unit = 4.0          # 子砖边长
    gap = 1.0           # 子砖内缩
    cell = unit * 3     # 一个字格
    step = cell + 2.0   # 字距
    rows = 7
    total_w = step * sum(len(GLYPHS[l][0]) + 1 for l in "QICHI")
    parts = []
    x0 = 0.0
    max_x = 0.0
    color_index = 0
    for letter in "QICHI":
        glyph = GLYPHS[letter]
        w = len(glyph[0])
        for ry, row in enumerate(glyph):
            for cx, v in enumerate(row):
                if v != "1":
                    continue
                for a in range(3):
                    for b in range(3):
                        n = (color_index * 7 + cx * 42 + a * 14 + ry * 13 + b * 7) % 43
                        frac = (x0 + cx * cell + a * unit) / total_w
                        idx = min(len(palette) - 1, int(frac * len(palette)))
                        color = palette[(idx + (2 if n < 3 else 0)) % len(palette)]
                        x = x0 + cx * cell + a * unit
                        y = ry * cell + b * unit
                        s = unit - gap
                        op = 0.85 + ((cx + ry) % 3) * 0.05
                        max_x = max(max_x, x + s)
                        parts.append(
                            f'<rect x="{x:.2f}" y="{y:.2f}" width="{s:g}" height="{s:g}" fill="{color}" opacity="{op:.2f}"/>'
                        )
                        parts.append(
                            f'<rect x="{x + s * 0.26:.2f}" y="{y + s * 0.26:.2f}" '
                            f'width="{s * 0.48:.2f}" height="{s * 0.48:.2f}" fill="{inner}" opacity="{op * inner_a:.2f}"/>'
                        )
        color_index += 1
        x0 += step * (w + 1)
    width = max_x + gap
    height = cell * rows
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.2f} {height:.2f}" '
            f'width="{width * 3:.0f}" height="{height * 3:.0f}" shape-rendering="crispEdges" role="img" aria-label="QICHI">')
    return "\n".join([head] + parts + ["</svg>"])



# ---------- 像素声波（首页主视觉） ----------

WAVE_COLS = 112          # 横向格子数
WAVE_HALF = 30           # 中线上下各最多几格
TILE_UNIT = 6.0          # 单格边长
TILE_GAP = 1.6           # 格子间留白


def _hash01(i: int, salt: int = 0) -> float:
    x = (i * 374761393 + salt * 668265263) & 0xFFFFFFFF
    x = ((x ^ (x >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((x ^ (x >> 16)) & 0xFFFF) / 65535.0


def _envelope(t: float) -> float:
    """t∈[0,1]，返回 0~1 的振幅：正中一座主峰，两侧交错次峰，两端收成细线。"""
    e = 0.035
    e += 0.98 * math.exp(-((t - 0.500) / 0.052) ** 2)   # 主峰（最高）
    e += 0.52 * math.exp(-((t - 0.395) / 0.030) ** 2)
    e += 0.60 * math.exp(-((t - 0.607) / 0.032) ** 2)
    e += 0.34 * math.exp(-((t - 0.300) / 0.028) ** 2)
    e += 0.30 * math.exp(-((t - 0.712) / 0.030) ** 2)
    e += 0.20 * math.exp(-((t - 0.214) / 0.026) ** 2)
    e += 0.17 * math.exp(-((t - 0.800) / 0.028) ** 2)
    e += 0.10 * math.exp(-((t - 0.132) / 0.024) ** 2)
    e += 0.08 * math.exp(-((t - 0.884) / 0.024) ** 2)
    e *= 0.36 + 0.64 * (math.sin(math.pi * t) ** 0.45)  # 两端收细
    return max(0.02, min(1.0, e))


def build_waveform(palette, inner: str, inner_a: float) -> str:
    unit, gap = TILE_UNIT, TILE_GAP
    cols, half = WAVE_COLS, WAVE_HALF
    width = cols * unit
    height = (half * 2 + 1) * unit
    mid = half
    parts: list[str] = []
    for c in range(cols):
        t = (c + 0.5) / cols
        amp = _envelope(t)
        jitter = 0.72 + 0.52 * _hash01(c, 1)
        rows = max(1, int(round(amp * half * jitter)))
        edge = t < 0.055 or t > 0.945          # 两端：抹平成一根细线，不冒尖也不抖动
        if edge:
            top = bottom = 0
        else:
            if _hash01(c, 7) < 0.07:            # 偶尔一根细尖（像录音里的爆音）
                rows += 1 + int(_hash01(c, 9) * 3)
            top = min(half, max(1, int(round(rows * (0.88 + 0.28 * _hash01(c, 3))))))
            bottom = min(half, max(1, int(round(rows * (0.88 + 0.28 * _hash01(c, 4))))))
        x = c * unit
        base = min(len(palette) - 1, int(t * len(palette)))
        for side, count in ((1, top), (-1, bottom)):
            for k in range(count if count else 1):
                y = (mid - side * k) * unit
                n = _hash01(c * 31 + k, 11)
                color = palette[(base + (2 if n < 0.10 else (0 if n > 0.90 else 0))) % len(palette)]
                s = unit - gap
                op = 0.86 + 0.14 * n
                parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{s:g}" height="{s:g}" fill="{color}" opacity="{op:.2f}"/>')
                parts.append(f'<rect x="{x + s * 0.28:.2f}" y="{y + s * 0.28:.2f}" width="{s * 0.44:.2f}" '
                             f'height="{s * 0.44:.2f}" fill="{inner}" opacity="{op * inner_a:.2f}"/>')
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" '
            f'width="{width:g}" height="{height:g}" shape-rendering="crispEdges" role="img" '
            f'aria-label="像素声波">')
    return chr(10).join([head] + parts + ["</svg>"])


# ---------- 页面 ----------

HIDDEN_PREFIX = "/qichiiiii"


def _load_posts(posts_dir: Path, order_file: Path, prefix: str) -> list[dict]:
    posts = []
    for path in sorted(posts_dir.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        meta, body = read_front_matter(raw)
        meta.setdefault("slug", path.stem)
        meta.setdefault("title", path.stem)
        meta.setdefault("date", "2026-01-01")
        meta.setdefault("summary", "")
        meta["_file"] = path.name
        page_html = md_to_html(body)
        if prefix:
            # 隐藏站里旧文章的图片/音视频是 /assets/media/...，统一补上站点前缀
            page_html = re.sub(r"([\"'])/assets/media/",
                               lambda m: m.group(1) + prefix + "/assets/media/", page_html)
        meta["html"] = page_html
        posts.append(meta)
    posts.sort(key=lambda m: m["date"], reverse=True)

    # 后台自定义的文章顺序（order.json 里的文件名列表）；没列到的排在后面
    order: list[str] = []
    if order_file.exists():
        try:
            data = json.loads(order_file.read_text(encoding="utf-8"))
            if isinstance(data, list):
                order = [str(x) for x in data]
        except Exception:
            order = []
    if order:
        rank = {name: i for i, name in enumerate(order)}
        posts.sort(key=lambda m: rank.get(m.get("_file", ""), len(order)))
    return posts


def _build_site(templates, content_dir: Path, out_dir: Path, prefix: str,
                extra_media: Path | None, shared_assets: Path, asset_v: str) -> int:
    base, index_tpl, list_tpl, post_tpl, page_tpl = templates
    posts = _load_posts(content_dir / "posts", content_dir / "order.json", prefix)

    out_dir.mkdir(parents=True, exist_ok=True)
    assets = out_dir / "assets"
    ignore = shutil.ignore_patterns("media") if prefix else None
    shutil.copytree(shared_assets, assets, ignore=ignore)
    if extra_media is not None and extra_media.is_dir():
        shutil.copytree(extra_media, assets / "media", dirs_exist_ok=True)
    (assets / "wave.svg").write_text(build_waveform(PALETTE_DAY, "#ffffff", 0.22), encoding="utf-8")
    (assets / "wave-dark.svg").write_text(build_waveform(PALETTE_NIGHT, "#38254b", 0.32), encoding="utf-8")

    def wrap(title: str, desc: str, body: str, page_class: str = "", canonical: str = "/") -> str:
        return fill(base, {
            "title": html.escape(title),
            "description": html.escape(desc),
            "site_title": SITE_TITLE,
            "site_url": SITE_URL,
            "canonical": SITE_URL + prefix + canonical,
            "body_class": page_class,
            "nav_posts": ' aria-current="page"' if canonical.startswith("/posts") else "",
            "content": body,
            "base": prefix,
            "asset_v": asset_v,
            "year": "2026",
        })

    # 首页
    items = []
    for p in posts:
        items.append(f"""      <a class="entry" href="{prefix}/posts/{p['slug']}/">
        <div class="entry-meta"><time datetime="{p['date']}">{fmt_date(p['date'])}</time></div>
        <h3 class="entry-title">{html.escape(p['title'])}</h3>
        <p class="entry-sum">{html.escape(p['summary'])}</p>
      </a>""")
    entries_html = chr(10).join(items) if items else '<p class="empty">还没有文章。</p>'

    (out_dir / "index.html").write_text(
        wrap(SITE_TITLE, SITE_DESC, index_tpl, "home", "/"), encoding="utf-8")

    (out_dir / "posts").mkdir(parents=True, exist_ok=True)
    (out_dir / "posts" / "index.html").write_text(
        wrap("文章", SITE_DESC, fill(list_tpl, {"entries": entries_html}),
             "listing", "/posts/"), encoding="utf-8")

    # 文章页
    for p in posts:
        body = fill(post_tpl, {
            "title": html.escape(p["title"]),
            "date": fmt_date(p["date"]),
            "raw_date": p["date"],
            "summary": html.escape(p["summary"]),
            "content": p["html"],
        })
        outdir = out_dir / "posts" / p["slug"]
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "index.html").write_text(
            wrap(p["title"], p["summary"] or SITE_DESC, body, "reading",
                 f"/posts/{p['slug']}/"), encoding="utf-8")

    # 独立页面
    for path in sorted(content_dir.glob("*.md")):
        meta, body_md = read_front_matter(path.read_text(encoding="utf-8"))
        slug = meta.get("slug", path.stem)
        body = fill(page_tpl, {
            "title": html.escape(meta.get("title", slug)),
            "content": md_to_html(body_md),
        })
        outdir = out_dir / slug
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "index.html").write_text(
            wrap(meta.get("title", slug), SITE_DESC, body, "reading", f"/{slug}/"),
            encoding="utf-8")

    # 404
    notfound = ('<main class="wrap"><div class="notfound">'
                '<p class="eyebrow">404</p><h1>这一格是空的</h1>'
                f'<p>页面不存在，或者被清掉了。<a href="{prefix}/">回首页</a></p></div></main>')
    (out_dir / "404.html").write_text(
        wrap("404", SITE_DESC, notfound, "reading", "/404.html"), encoding="utf-8")
    return len(posts)


def render_site() -> None:
    templates = (
        (ROOT / "templates" / "base.html").read_text(encoding="utf-8"),
        (ROOT / "templates" / "index.html").read_text(encoding="utf-8"),
        (ROOT / "templates" / "list.html").read_text(encoding="utf-8"),
        (ROOT / "templates" / "post.html").read_text(encoding="utf-8"),
        (ROOT / "templates" / "page.html").read_text(encoding="utf-8"),
    )

    if OUT.exists():
        for item in sorted(OUT.rglob("*"), key=lambda x: len(x.parts), reverse=True):
            if item.is_file() or item.is_symlink():
                item.unlink()
            else:
                item.rmdir()
    OUT.mkdir(parents=True, exist_ok=True)

    # 静态资源版本号：内容一变 URL 就变，浏览器不会继续用旧缓存
    import hashlib
    _h = hashlib.sha1()
    for _name in ("style.css", "blocks.js", "toc.js", "lightbox.js"):
        _h.update((ROOT / "static" / _name).read_bytes())
    asset_v = _h.hexdigest()[:10]

    n_public = _build_site(templates, ROOT / "content", OUT, "", None,
                           ROOT / "static", asset_v)
    n_hidden = _build_site(templates, ROOT / "content_hidden",
                           OUT / HIDDEN_PREFIX.strip("/"), HIDDEN_PREFIX,
                           ROOT / "static_hidden" / "media", ROOT / "static", asset_v)

    if "--dev" in sys.argv:
        dev = ROOT / "_dev"
        for f in dev.glob("*.html"):
            shutil.copy(f, OUT / f.name)
        print("已带上调试页（--dev）")

    print(f"构建完成：公开 {n_public} 篇 / 隐藏 {n_hidden} 篇 → {OUT}")


if __name__ == "__main__":
    render_site()
