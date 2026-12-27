# qichi-site

[qichi.online](https://qichi.online) 的源码。手写的静态站：Markdown 写稿 → 一个 Python 脚本构建成 HTML → Caddy 直接伺服。没有框架、没有数据库、没有后台。

## 目录

```
content/posts/*.md     文章（front-matter: title / slug / date / summary）
content/*.md           独立页面（如 about.md）
templates/             base / index / post / page 四个模板
static/                style.css、blocks.js（背景像素动画）、katex/（公式，本地打包）
build.py               构建脚本
deploy.sh              构建 + 上传 + 切版本
out/                   构建产物（不入库）
```

## 依赖

- Python 3 + `markdown`（`pip install markdown`）
- 构建命令里的解释器路径按本机写死在 `deploy.sh` 里，换机器要改那一行

## 本地预览

```bash
python build.py --dev          # --dev 会额外带上 _dev/ 下的调试页
python -m http.server 8099 --directory out
# 打开 http://127.0.0.1:8099/
```

## 管理文章（post.py）

不用手动建文件，直接用这个：

```bash
python post.py list                  # 列出所有文章
python post.py new "标题"             # 新建，自动生成日期和 URL（中文标题转拼音）
python post.py new "标题" -s my-slug  # 想自己定 URL 就用 -s
python post.py open 关键词            # 用默认编辑器打开
python post.py rm 关键词              # 删除（移到 _trash/，能恢复）
python post.py publish               # 构建并部署上线
```

`new` 生成的骨架长这样，`summary` 记得填（列表页显示的就是它）：

```markdown
---
title: 标题
slug: url-slug
date: 2026-12-01
summary:
---

正文。支持 `$行内公式$`、`$$行间公式$$`、表格、代码块。
```

URL 由 `slug` 决定（`/posts/<slug>/`），文件名只影响排序。




## 图片放大（灯箱）

文章正文里的图片（`.prose img`）现在可点击：点一下全屏放大（深色遮罩 + 图 + alt 说明 + 右上角 ×），点图片/遮罩/× 或按 Esc 关闭，关闭后焦点回原处。脚本 `static/lightbox.js`，只在文章页有 `.prose` 时生效，其他页面无影响；公式里的图会跳过。

## 文章页大纲

文章页左侧有目录（`static/toc.js` 生成）：

- 自动抓正文里的 `h2/h3/h4`，按层级缩进，点击平滑定位；
- 点「目录」按钮折叠/展开，状态记在 `localStorage`；
- 滚动时高亮当前章节（底部会自动高亮最后一节）；
- 标题少于 2 个时整个目录不显示；
- 窄屏（<1200px）默认收起、贴在底部，点开是浮层，点完自动收起。

写文章时只要正常用 `##`/`###` 分节，不用做别的。


## 图片

正文里正常写 Markdown：

```markdown
![说明文字](/assets/media/20261203-171442-img.png)
```

后台编辑器里三种插入方式：点「＋ 图片 / 音频 / 视频」选文件、**直接 Ctrl+V 粘贴**截图、把文件**拖进页面**。会自动上传到服务器的 `static/media/`（音视频先转码压缩），并在光标处插入对应标签。

`.md` 文件的处理不一样：点「⇪ 导入 .md」或**把 .md 拖进页面**，是把内容**读进编辑器**（标题/日期/摘要/正文自动填好），不会立刻发布——检查完点「保存并发布」才上线。

- 支持 png / jpg / gif / webp，单张上限 8MB；
- 图片没有压缩处理（服务器上没装图像库），大图请自己先压一下；
- 手动放图也可以：把文件丢进 `static/media/`，部署后路径就是 `/assets/media/文件名`；
- 附件只存在服务器上（`static/media/`），**不下载到本地、不进 git**；部署只同步 `content/` 和代码。


## 音频与视频

同一套插入流程（选文件 / 拖进编辑框都可以），会按类型生成不同标签：

```html
<audio controls preload="none" src="/assets/media/xxx.mp3"></audio>
<video controls playsinline preload="metadata" src="/assets/media/xxx.mp4"></video>
```

| 类型 | 格式 | 上限 |
|---|---|---|
| 图片 | png / jpg / gif / webp | 8MB（走 base64，可粘贴） |
| 音频 | mp3 / m4a / aac / ogg / wav / flac | 150MB |
| 视频 | mp4 / webm / mov | 150MB |

音视频走**原始二进制上传**（不套 base64），大文件不会把内存撑爆。服务器没有转码，所以 mp4 请用 H.264 + AAC 编码，否则部分浏览器放不了。

## URL 规则

**默认一律取编号**：当前有几篇就往后排（不填 URL 时）。地址形如 `/posts/5/`。

只有你**手动在「URL 片段」里填了**才用你填的（英文小写、数字、连字符）。导入 `.md` 时，文件里原有的 `slug:` 会被忽略，改用编号。


### 上传后自动压缩

服务器上装了 ffmpeg（优先用 `imageio-ffmpeg` 带的静态新版 v9，系统自带的 4.4 解不了 `ipcm` 这类轨道），音视频上传完立刻转码再入库：

| 类型 | 处理 | 效果 |
|---|---|---|
| 视频 | H.264 / 720p（宽度上限 1280）、CRF 28、音频 AAC 96k、`+faststart` | 1080p 原片通常压到 1/5 ~ 1/10，且能边下边播 |
| 音频 | mp3 128k | WAV/FLAC 一般压到 1/8 以下 |

- 失败或超时（40 分钟）会**保留原文件**并在上传提示里说明，不会丢文件；
- 压缩后扩展名统一成 `.mp4` / `.mp3`，插进文章的标签用的是最终 URL；
- 后台会显示 `已插入 ✓ 1.2MB → 76KB` 这样的对比；
- 图片目前**不压缩**（只限 8MB），需要的话可以再装 Pillow 做等比缩放。


### 附件清理

- **删除文章**是**真删**：`.md` 直接 unlink，它引用过、且没有别的文章再引用的附件也一并 unlink（不保留副本，删了就从磁盘消失）；
- 保存文章**不做**任何删除，避免把正在编辑还没插入的图误删；
- 压缩产生的中间文件用 `<名字>.tmp.<ext>` 命名，转码成功后原文件才删除；
- 想留退路就在删除前先在本地 `git commit`，文章的 `.md` 有 git 历史可查（附件只有本地有副本时同样）。

### 图片压缩（可选）

编辑器里有「压缩图片」勾选框，默认勾上：等比缩到宽 ≤1600，带透明的转 WebP（q88），不带的转 JPEG（q82）。取消勾选则原样保存（8MB 上限不变）。动图 GIF 不处理。


### 导入带图片的 md

导入 `.md` 后，编辑器会扫正文里的**本地相对路径图片**（如 `images/01-components/xx.png`）并提示还剩几张。把**图片或整个 `images` 文件夹拖进页面**（也可以点「＋ 图片 / 音频 / 视频」多选），会按相对路径或文件名配对，逐张上传并自动把正文里的路径换成线上地址。

- 支持拖文件夹（Chrome / Edge / Firefox 的 `webkitGetAsEntry`，递归读取）——直接把 md 和 `images/` 一起拖进来最省事；
- 匹配宽松：`images/a/b.png` 与文件名 `b.png` 都能对上；
- **对不上的图片会被跳过**（正文还有未替换的本地图时，拖进来/选进来的其它图片不再往正文插），并提示跳过了哪几张；等全部待替换图片处理完，才恢复“新图插入”行为；
- 还有未替换的本地图片时点保存会弹确认；
- 浏览器拿不到 md 里写的磁盘路径，图片必须由你提供（拖进来或选中）。


## 文章列表顺序

`/posts/` 的文章顺序可以在后台左侧调整：拖动每篇前面的 `≡`，或点 `↑` `↓`（手机上更好点）。松手即自动保存、重新构建并上线。

顺序存在服务器的 `content/order.json`（文件名数组，从新到旧按显示顺序），`build.py` 读取它；不在列表里的文章按日期倒序接在后面。没动过顺序时默认仍是日期倒序。后台新建、删除文章会自动同步这个文件。


## 隐藏站（/qichiiiii/）

- 公开站：`https://qichi.online/`，内容在 `content/posts/`（+ `content/order.json`），附件在 `static/media/`（构建后 `/assets/media/...`）。
- 隐藏站：`https://qichi.online/qichiiiii/`，内容在 `content_hidden/posts/`（+ `content_hidden/order.json`），附件在 `static_hidden/media/`（构建后 `/qichiiiii/assets/media/...`）。没有密码，公开站不链接它。
- `build.py` 一次构建两套站：公开站输出到 `out/`，隐藏站输出到 `out/qichiiiii/`；模板里统一用 `{{base}}` 拼站内路径。
- 后台 `https://qichi.online/admin` 靠 Caddy 反代到本机 8787 的 admin 服务，并加了 HTTP Basic Auth（用户名 `qichi`，密码见 Caddyfile 里的 bcrypt 哈希）；请求用 `X-Site: public|private` 区分两套数据。
- 隐藏站文章里旧的 `/assets/media/...` 地址会在构建时自动补成 `/qichiiiii/assets/media/...`。

## 网页后台（/admin）

浏览器打开 <https://qichi.online/admin>，输入用户名 `qichi` 和密码（Basic Auth，密码哈希存在 Caddyfile 里）。页头有「公开站 / 隐藏站」切换，两套文章独立管理。保存后服务器会**自动重新构建并切换版本**，不用在本机做任何事。

- **支持直接上传 `.md` 文件**：点「↑ 上传 .md」可多选，带 front-matter 就按里面的 title/slug/date/summary；没有就按文件名推断（标题=文件名、URL=文件名转小写连字符）。同 slug 再上传视为覆盖。
- 认证走 Caddy 的 HTTP Basic Auth，密码只以 bcrypt 哈希存在 `Caddyfile` 里；
- 后台服务 `admin/app.py` 只监听 docker 网桥 `172.20.0.1:8787`，外网必须过 Caddy 的认证；
- 文章文件在服务器的 `~/qichi-site-src/content/posts/`，删除会移到 `_trash/`；
- 服务由 systemd 托管：`sudo systemctl status|restart qichi-admin`。

## 部署链路

`deploy.sh` 现在不在本机构建，而是：

1. 先把服务器上的 `content/` 和 `content_hidden/` 拉回来并**整目录覆盖**本地（服务器是唯一来源）；
2. 上传源码到 `~/qichi-site-src`；
3. 在服务器上 `python3 build.py`，成功后才切换 `current` 软链。

构建失败时线上保持旧版本，不会出现半成品。

## 本机部署（旧说明保留）

```bash
bash deploy.sh              # 版本号自动取时间戳
bash deploy.sh 20261201-v5  # 指定版本号
```

流程：构建 → tar 到服务器 `~/blog/caddy/config/qichi-site/releases/<版本>` → 切 `current` 软链。上一版留在 `releases/` 里，回滚只需把软链指回去。

## 几个坑（改之前先看）

- Markdown 解析器要 `tab_length=2`。原文用 3 空格缩进子列表，默认 4 空格会把嵌套列表压平成一整段。
- 背景画布是 `position: fixed` 铺满视口，单独一层；正文元素不要设不透明底色，否则会挡住它。
- `body` 的 class（`home` / `reading`）决定背景动画是否跑"落方块"：`reading` 只留飘浮像素。
- 文章容器类名不能叫 `.reading`，那是给 `body` 用的（踩过，会把整页压成 720px）。
