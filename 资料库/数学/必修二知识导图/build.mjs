#!/usr/bin/env node
// 构建脚本：Markdown 大纲 → 可离线打开的思维导图 HTML
// 用法：node build.mjs   （改完 必修二知识导图.md 后重新运行即可）
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const dir = path.dirname(fileURLToPath(import.meta.url));
const mdFile = path.join(dir, '必修二知识导图.md');
const outFile = path.join(dir, '必修二知识导图.html');
const src = (name) => readFileSync(path.join(dir, 'src', name), 'utf8');
// 模板结构固定，补丁按源码文本匹配，所以锁定版本
const MARKMAP_CLI = 'markmap-cli@0.18.13';

// 1) 用 markmap-cli 生成基础页面（资源全部内联）
const tmp = mkdtempSync(path.join(tmpdir(), 'mm-build-'));
const rawFile = path.join(tmp, 'raw.html');
execFileSync('npx', ['-y', MARKMAP_CLI, '--no-open', '--offline', '-o', rawFile, mdFile], {
  cwd: dir,
  stdio: ['ignore', 'pipe', 'pipe']
});
let html = readFileSync(rawFile, 'utf8');
rmSync(tmp, { recursive: true, force: true });

// 2) 打补丁：每条必须恰好命中一次，否则说明模板变了，直接报错
function patch(label, search, replacement) {
  const count =
    typeof search === 'string'
      ? html.split(search).length - 1
      : (html.match(new RegExp(search.source, 'g')) || []).length;
  if (count !== 1) throw new Error(`[build] 补丁「${label}」命中 ${count} 处（应为 1 处）`);
  html = html.replace(search, replacement);
}

patch('页面标题', '<title>Markmap</title>', '<title>必修二知识导图 · 数学 × 物理</title>');
patch(
  '默认浅色主题',
  /if \(window\.matchMedia\("\(prefers-color-scheme: dark\)"\)\.matches\) \{\s*document\.documentElement\.classList\.add\("markmap-dark"\);\s*\}/,
  ''
);
patch(
  '折叠圆点：左侧节点画在左端',
  'mmCircleMerge.attr("cx", (d) => d.state.rect.width)',
  'mmCircleMerge.attr("cx", (d) => d.state.isLeft ? 0 : d.state.rect.width)'
);
patch(
  '连线起点：左侧分支从父节点左缘出发',
  'origSource.state.rect.x + origSource.state.rect.width,',
  'origSource.state.rect.x + (origTarget.state.isLeft ? 0 : origSource.state.rect.width),'
);
patch(
  '连线终点：左侧分支止于子节点右缘',
  /origTarget\.state\.rect\.x,(\s*)origTarget\.state\.rect\.y \+ origTarget\.state\.rect\.height \+ lineWidth\(origTarget\)/,
  'origTarget.state.rect.x + (origTarget.state.isLeft ? origTarget.state.rect.width : 0),$1origTarget.state.rect.y + origTarget.state.rect.height + lineWidth(origTarget)'
);
patch(
  '连线出现动画的起点',
  /pathOrigin = \[(\s*)originRect\.x \+ originRect\.width,/,
  'pathOrigin = [$1originRect.x + (d.target.state.isLeft ? 0 : originRect.width),'
);
patch(
  '连线消失动画的终点',
  /pathTarget = \[(\s*)targetRect\.x \+ targetRect\.width,/,
  'pathTarget = [$1targetRect.x + (d.target.state.isLeft ? targetRect.width : 0),'
);
patch(
  '节点出现的位置',
  'originRect.x + originRect.width - d.state.rect.width',
  '(d.state.isLeft ? originRect.x : originRect.x + originRect.width - d.state.rect.width)'
);
patch(
  '节点收起的位置',
  'const targetX = targetRect.x + targetRect.width - d.state.rect.width;',
  'const targetX = d.state.isLeft ? targetRect.x : targetRect.x + targetRect.width - d.state.rect.width;'
);
patch(
  '下划线出现动画',
  'mmLineEnter.attr("x1", (d) => d.state.rect.width).attr("x2", (d) => d.state.rect.width);',
  'mmLineEnter.attr("x1", (d) => d.state.isLeft ? 0 : d.state.rect.width).attr("x2", (d) => d.state.isLeft ? 0 : d.state.rect.width);'
);
patch(
  '下划线收起动画',
  'this.transition(mmLineExit).attr("x1", (d) => d.state.rect.width).attr("stroke-width", 0);',
  'this.transition(mmLineExit).attr("x1", (d) => d.state.isLeft ? 0 : d.state.rect.width).attr("stroke-width", 0);'
);
// markmap-cli 只把数字配置写进页面，颜色数组会被丢掉，这里直接注入。
// colorFreezeLevel 的 1 是根节点本身，所以按一级分支冻结要填 2。
// 第一个颜色属于根节点，后面依次对应九个一级分支（顺序与 md 一致）：
// 考情与用法（灰）、第 9–15 章（蓝、紫、青、橄榄、琥珀、橙）、物理索引（提分工程的物理青）。
const PALETTE = ['#111827', '#475569', '#1d6fd8', '#2563eb', '#7c3aed', '#0891b2', '#65a30d', '#d97706', '#ea580c', '#0e8f86'];
patch(
  '按一级分支配色',
  '(getOptions || markmap.deriveOptions)(jsonOptions)',
  `(getOptions || markmap.deriveOptions)(Object.assign({}, jsonOptions, ${JSON.stringify({
    color: PALETTE,
    colorFreezeLevel: 2
  })}))`
);
// 节点的样式类由库在每次重绘时统一生成，所以"左侧"和"搜索命中"都从节点数据里读
patch(
  '节点样式钩子（左侧、搜索命中）',
  'return ["markmap-node", ((_a = d.payload) == null ? void 0 : _a.fold) && "markmap-fold"].filter(Boolean).join(" ");',
  'return ["markmap-node", d.state.isLeft && "markmap-left", ((_a = d.payload) == null ? void 0 : _a.fold) && "markmap-fold", d.state.hit && "markmap-hit"].filter(Boolean).join(" ");'
);

// 3) 注入：左右布局（在创建导图之前）、样式、顶栏脚本（在创建导图之后）
for (const name of ['relayout.js', 'app.js']) {
  if (src(name).includes('</script')) throw new Error(`[build] src/${name} 含有 </script>，无法内联`);
}
const MAIN = '<script>((getMarkmap, getOptions, root2, jsonOptions) => {';
patch('注入左右布局脚本', MAIN, `<script>\n${src('relayout.js')}\n</script>\n${MAIN}`);
patch('注入样式', '</head>', `<style>\n${src('app.css')}\n</style>\n</head>`);
patch('注入顶栏脚本', '</body>', `<script>\n${src('app.js')}\n</script>\n</body>`);

writeFileSync(outFile, html);
const kb = Math.round(Buffer.byteLength(html) / 1024);
const cdnRefs = (html.match(/cdn\.jsdelivr\.net|unpkg\.com/g) || []).length;
console.log(`已生成 ${path.basename(outFile)}（${kb} KB，仍引用外部 CDN ${cdnRefs} 处）`);
