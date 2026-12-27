#!/bin/bash
# 幂等发布到 GitHub Pages（定时任务每轮末尾调用；手动也可以跑）。
#   1. Markdown 文档 → 同名 HTML（pandoc），Pages 上可直接阅读
#   2. 刷新 index.html 的进度数据（tools/gen.cjs）
#   3. git 提交；gh 已登录时：仓库不存在就创建、推送、首次开启 Pages
# 首次需要人工做一次：gh auth login（或网页建仓库 + 开 Pages），之后全自动。
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
OWNER="OtherCoding"
REPO="gaoyi-workbench"

# 系统代理：浏览器走它，命令行默认不继承；本机直连 github.com 会 TLS 握手超时，gh 的 API 调用必须走系统代理（SSH 推送不受影响）
PX="$(scutil --proxy 2>/dev/null | awk '/HTTPSEnable : 1/{f=1} f && /HTTPSProxy :/{h=$3} f && /HTTPSPort :/{p=$3} END{if (h != "" && p != "") print "http://" h ":" p}')"
if [ -n "$PX" ]; then export https_proxy="$PX" HTTPS_PROXY="$PX" http_proxy="$PX" HTTP_PROXY="$PX"; fi

PANDOC="$(command -v pandoc || echo /Users/format/.zcode/preinstalled-tools/production/bin/pandoc)"
for f in README 01-英语执行手册 02-数学执行手册 03-物理执行手册 04-资源库; do
  if [ -f "$f.md" ]; then
    title="${f#*-}"; [ "$f" = "README" ] && title="总说明"
    # 三份执行手册在左上角固定一个「返回工作台」小链接（样式与链接体分开注入，
    # 样式走 <head>，链接走 <body> 开头；href 相对本仓库根，指向 index.html）
    extra=()
    case "$f" in
      01-*|02-*|03-*)
        extra=(--include-in-header tools/back-home-style.html --include-before-body tools/back-home-link.html)
        ;;
    esac
    "$PANDOC" -f gfm -t html5 -s --metadata title="$title" --metadata lang=zh-CN -c doc.css \
      "${extra[@]+"${extra[@]}"}" -o "$f.html" "$f.md" 2>.cache/pandoc.log
  fi
done

node tools/gen.cjs

if [ ! -d .git ]; then
  git init -q -b main
  git remote add origin "git@github.com:$OWNER/$REPO.git"
fi
git add -A
git commit -q -m "更新 $(date '+%m-%d %H:%M')" || echo "没有变化，无需提交"

if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
  # gh 查询偶发超时（12-28 04:02 一次）：重试一次；仓库已存在时 create 报「already exists」不算失败
  if ! gh repo view "$OWNER/$REPO" >/dev/null 2>&1 && { sleep 2; ! gh repo view "$OWNER/$REPO" >/dev/null 2>&1; }; then
    gh repo create "$REPO" --public --description "高一三科提分工作台：物理公式手册、数学通关手册、英语词表、错题本" >/dev/null || gh repo view "$OWNER/$REPO" >/dev/null
  fi
  git pull --rebase -q origin main 2>/dev/null || true
  git push -q -u origin main
  if ! gh api "repos/$OWNER/$REPO/pages" >/dev/null 2>&1; then
    gh api -X POST "repos/$OWNER/$REPO/pages" -f build_type=legacy -f "source[branch]=main" -f "source[path]=/" >/dev/null
  fi
  echo "已发布：https://$(echo "$OWNER" | tr '[:upper:]' '[:lower:]').github.io/$REPO/  （Pages 更新约 1 分钟后生效）"
else
  echo "gh 未登录：已本地提交，跳过推送。登录一次即可：gh auth login"
fi
