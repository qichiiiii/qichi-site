#!/usr/bin/env bash
# 构建并部署 qichi.online
# 用法：./deploy.sh [版本说明]
#
# 流程：先把服务器上的文章拉回来（可能在浏览器后台里改过）
#      → 上传源码 → 在服务器上构建并切版本
set -euo pipefail
cd "$(dirname "$0")"

HOST="ubuntu@106.55.34.227"
SSHOPT=(-i ~/.ssh/wbserver -o IdentitiesOnly=yes -o BatchMode=yes)
SRC="/home/ubuntu/qichi-site-src"

MEDIA_ARG="${1:-}"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# 服务器是内容的唯一来源：整目录替换，本地多出来的文章/附件会被清掉
if [ "$MEDIA_ARG" = "--media" ]; then
  echo "==> 1/3 拉回服务器上的文章与附件（覆盖本地）"
  ssh "${SSHOPT[@]}" "$HOST" "tar czf - -C $SRC content static/media 2>/dev/null" | tar xzf - -C "$TMP"
  rm -rf content static/media
  mv "$TMP/content" content
  if [ -d "$TMP/static/media" ]; then mv "$TMP/static/media" static/media; fi
else
  echo "==> 1/3 拉回服务器上的文章（覆盖本地；附件要加 --media）"
  ssh "${SSHOPT[@]}" "$HOST" "tar czf - -C $SRC content" | tar xzf - -C "$TMP"
  mkdir -p content/posts
  rm -rf content
  mv "$TMP/content" content
  mkdir -p content/posts
fi
touch content/posts/.gitkeep

echo "==> 2/3 上传源码"
tar -czf - --exclude=out --exclude=.git --exclude=_dev --exclude=_trash --exclude=_server_v4 --exclude=__pycache__ --exclude=static/media \
    content templates static build.py post.py admin \
  | ssh "${SSHOPT[@]}" "$HOST" "mkdir -p $SRC && tar xzf - -C $SRC"

echo "==> 3/3 服务器构建并切换版本"
VER=$(ssh "${SSHOPT[@]}" "$HOST" "sudo systemctl restart qichi-admin; cd ~/admin && python3 app.py publish")
echo "==> 完成：https://qichi.online/  （版本 $VER）"
