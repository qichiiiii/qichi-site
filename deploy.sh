#!/usr/bin/env bash
# 构建并部署 qichi.online（公开站 + 隐藏站 /qichiiiii/）
# 用法：./deploy.sh
#
# 流程：先把服务器上的两套文章拉回来（可能在浏览器后台里改过）
#      → 上传源码 → 在服务器上构建并切版本
set -euo pipefail
cd "$(dirname "$0")"

HOST="ubuntu@106.55.34.227"
SSHOPT=(-i ~/.ssh/wbserver -o IdentitiesOnly=yes -o BatchMode=yes)
SRC="/home/ubuntu/qichi-site-src"

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# 文章只在服务器上：整目录替换，本地多出来的会被清掉
echo "==> 1/3 拉回服务器上的文章（公开站 + 隐藏站，覆盖本地）"
ssh "${SSHOPT[@]}" "$HOST" "tar czf - -C $SRC content content_hidden 2>/dev/null || tar czf - -C $SRC content" | tar xzf - -C "$TMP"
rm -rf content content_hidden
mv "$TMP/content" content
if [ -d "$TMP/content_hidden" ]; then mv "$TMP/content_hidden" content_hidden; fi
mkdir -p content/posts content_hidden/posts
touch content/posts/.gitkeep

echo "==> 2/3 上传源码"
tar -czf - --exclude=out --exclude=.git --exclude=_dev --exclude=_trash --exclude=_server_v4 --exclude=__pycache__ --exclude=static/media --exclude=static_hidden \
    content content_hidden templates static build.py post.py admin \
  | ssh "${SSHOPT[@]}" "$HOST" "mkdir -p $SRC && tar xzf - -C $SRC"

echo "==> 3/3 服务器构建并切换版本"
VER=$(ssh "${SSHOPT[@]}" "$HOST" "sudo systemctl restart qichi-admin; cd ~/admin && python3 app.py publish")
echo "==> 完成：https://qichi.online/  /qichiiiii/  （版本 $VER）"
