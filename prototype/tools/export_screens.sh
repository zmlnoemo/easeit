#!/usr/bin/env bash
# 从环境变量读取 FIGMA_TOKEN，批量导出高保真屏幕
set -u
cd "$(dirname "$0")/.." || exit 1
mkdir -p screens

if [ -z "${FIGMA_TOKEN:-}" ]; then
  echo "FIGMA_TOKEN 未设置" >&2
  exit 1
fi

# 节点ID|中文名
MATRIX=(
"1213:1809|主页面"
"1041:2084|定义社交"
"1362:2768|定义社交1"
"1143:1469|模拟对话A"
"1207:1095|模拟对话B"
"1202:1090|模拟对话C"
"1273:1703|评估报告"
"1206:1094|辐射图"
"1288:1437|报告详情"
"1193:1877|复盘页A"
"1198:2273|复盘页B"
"1208:1178|模块273"
"1261:3330|模块285"
"1208:1277|模块275"
"1213:1809|主页面"
)

for row in "${MATRIX[@]}"; do
  id="${row%%|*}"
  name="${row##*|}"
  safe="${name}_${id//:/_}"
  out="screens/${safe}.png"
  [ -s "$out" ] && { echo "skip $safe"; continue; }
  printf '%-28s ' "$safe"
  python3 tools/figma_export.py "$id" "$out" 2 2>&1 | tail -1
  sleep 0.4
done

echo "---"
ls -lh screens/ 2>/dev/null | tail -n +2
