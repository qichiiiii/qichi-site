#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qichi.online 文章管理

用法（在 qichi-site 目录下）：
    python post.py list                列出所有文章
    python post.py new "标题"           新建一篇（自动生成 slug 与日期）
    python post.py new "标题" -s my-slug  指定 URL 片段
    python post.py open 关键词          用系统默认编辑器打开
    python post.py rm 关键词            删除（移到 _trash/，可恢复）
    python post.py publish             构建并部署到线上

说明：
- 文章文件是 content/posts/YYYY-MM-DD-slug.md，头部 4 行 front-matter。
- 删除只是把文件挪到 _trash/，想恢复就挪回来；真要彻底删掉自己删文件夹。
- publish 需要能连服务器（22 端口），网络不通时只构建、不部署。
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POSTS = ROOT / "content" / "posts"
TRASH = ROOT / "_trash"
PY = sys.executable


# ---------- 小工具 ----------

def slugify(text: str) -> str:
    """英文转小写连字符；中文尝试用 pypinyin 转拼音，没装就退化成日期。"""
    text = text.strip()
    try:
        from pypinyin import lazy_pinyin

        parts = lazy_pinyin(text)
        ascii_text = "-".join(parts)
    except Exception:
        ascii_text = text

    ascii_text = ascii_text.lower()
    ascii_text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", ascii_text)
    ascii_text = re.sub(r"-{2,}", "-", ascii_text).strip("-")

    # 还剩下非 ASCII（中文），说明没法转拼音，用日期兜底
    if not ascii_text or re.search(r"[^\x00-\x7f]", ascii_text):
        return "post-" + datetime.now().strftime("%m%d%H%M")
    return ascii_text[:60]


def next_slug() -> str:
    """没手填 URL 时按顺序往后排：已有 1/2/3 就给 4。"""
    nums = []
    for q in POSTS.glob("*.md"):
        sl = read_meta(q).get("slug", "")
        if sl.isdigit():
            nums.append(int(sl))
    return str(max(nums) + 1) if nums else str(len(list(POSTS.glob("*.md"))) + 1)


def read_meta(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    meta = {}
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            for line in text[3:end].strip().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
    return meta


def all_posts() -> list[Path]:
    return sorted(POSTS.glob("*.md"), reverse=True)


def find(query: str) -> Path | None:
    """按序号、slug、文件名片段、标题片段找一篇文章。"""
    posts = all_posts()
    if query.isdigit():
        i = int(query) - 1
        if 0 <= i < len(posts):
            return posts[i]
    q = query.lower()
    for p in posts:
        meta = read_meta(p)
        if q in p.stem.lower() or q in meta.get("slug", "").lower() or q in meta.get("title", "").lower():
            return p
    return None


# ---------- 命令 ----------

def cmd_list(_args) -> None:
    posts = all_posts()
    if not posts:
        print("还没有文章。用 python post.py new \"标题\" 新建一篇。")
        return
    print(f"{'#':>2}  {'日期':<10}  {'URL':<26}  标题")
    print("-" * 72)
    for i, p in enumerate(posts, 1):
        m = read_meta(p)
        body = p.read_text(encoding="utf-8")
        chars = len(re.sub(r"^---.*?---", "", body, flags=re.S).strip())
        print(f"{i:>2}  {m.get('date','?'):<10}  {m.get('slug', p.stem):<26}  {m.get('title', p.stem)}  ({chars} 字)")
    print(f"\n共 {len(posts)} 篇。线上地址：https://qichi.online/posts/<URL>/")


def cmd_new(args) -> None:
    title = " ".join(args.title).strip()
    if not title:
        title = input("标题：").strip()
    if not title:
        sys.exit("标题不能为空")

    date = datetime.now().strftime("%Y-%m-%d")
    slug = args.slug or slugify(title)
    path = POSTS / f"{date}-{slug}.md"
    if path.exists():
        sys.exit(f"已存在：{path.name}")

    path.write_text(
        f"""---
title: {title}
slug: {slug}
date: {date}
summary: 
---

在这里开始写。

正文支持 `$行内公式$`、`$$行间公式$$`、表格、代码块、列表。
""",
        encoding="utf-8",
    )
    print(f"已创建：content/posts/{path.name}")
    print(f"  标题 {title}")
    print(f"  URL  https://qichi.online/posts/{slug}/")
    print("\n下一步：")
    print(f"  1. 打开编辑    python post.py open {slug}")
    print(f"  2. 补一句 summary（首页和列表页显示的就是它）")
    print(f"  3. 发布上线    python post.py publish")


def cmd_open(args) -> None:
    p = find(args.query)
    if not p:
        sys.exit(f"没找到：{args.query}（先 python post.py list 看看）")
    print(f"打开 {p.name}")
    if os.name == "nt":
        os.startfile(p)  # noqa: S606
    else:
        subprocess.run(["xdg-open", str(p)], check=False)


def cmd_rm(args) -> None:
    p = find(args.query)
    if not p:
        sys.exit(f"没找到：{args.query}（先 python post.py list 看看）")
    meta = read_meta(p)
    if not args.yes:
        print(f"要删除：{meta.get('title', p.stem)}  ({p.name})")
        if input("确认？(y/N) ").strip().lower() not in ("y", "yes"):
            print("已取消")
            return
    TRASH.mkdir(exist_ok=True)
    target = TRASH / f"{datetime.now():%Y%m%d-%H%M%S}-{p.name}"
    shutil.move(str(p), str(target))
    print(f"已移到 _trash/{target.name}")
    print("想恢复：把它挪回 content/posts/ 即可")
    print("别忘了 python post.py publish 才会从线上撤下")


def cmd_publish(args) -> None:
    if args.no_deploy:
        print("== 本地构建 ==")
        r = subprocess.run([PY, "build.py"], cwd=ROOT)
        sys.exit(0 if r.returncode == 0 else "构建失败")
    if not shutil.which("bash"):
        print("没找到 bash，无法调用 deploy.sh。请在 Git Bash 里执行：bash deploy.sh")
        return
    print("== 发布：拉回线上文章 → 上传源码 → 服务器构建 ==")
    r = subprocess.run(["bash", "deploy.sh"], cwd=ROOT)
    if r.returncode:
        sys.exit("发布失败（多半是 22 端口不通，换个网络再试）")
    print()
    print("完成。线上：https://qichi.online/posts/")



def main() -> None:
    ap = argparse.ArgumentParser(description="qichi.online 文章管理")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="列出所有文章").set_defaults(func=cmd_list)

    p_new = sub.add_parser("new", help="新建一篇文章")
    p_new.add_argument("title", nargs="*", help="标题")
    p_new.add_argument("-s", "--slug", help="指定 URL 片段（英文/数字）")
    p_new.set_defaults(func=cmd_new)

    p_open = sub.add_parser("open", help="用默认编辑器打开")
    p_open.add_argument("query")
    p_open.set_defaults(func=cmd_open)

    p_rm = sub.add_parser("rm", help="删除文章（移到 _trash/）")
    p_rm.add_argument("query", help="序号 / slug / 标题片段")
    p_rm.add_argument("-y", "--yes", action="store_true", help="不问直接删")
    p_rm.set_defaults(func=cmd_rm)

    p_pub = sub.add_parser("publish", help="构建并部署")
    p_pub.add_argument("--no-deploy", action="store_true", help="只构建，不上传")
    p_pub.set_defaults(func=cmd_publish)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
