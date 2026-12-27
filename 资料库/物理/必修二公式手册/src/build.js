// build.js — 校验内容并打包成单文件 HTML。
//   node build.js            校验 + 打包（输出到上级目录的 必修一公式手册.html）
//   node build.js --check    只校验
//   node build.js --meta     仅从 B 站元数据重新生成 src/data/course.json（需要 raw/videos.json）
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = __dirname;
const DATA = path.join(ROOT, 'data');
const LESSONS = path.join(DATA, 'lessons');
const args = process.argv.slice(2);

/* ---------- 元数据 ---------- */
if (args.includes('--meta')) {
  const src = process.env.VIDEOS_JSON || '/tmp/bili_177964/raw/videos.json';
  const videos = JSON.parse(fs.readFileSync(src, 'utf8'));
  const owner = videos[0].owner.name;
  const chapters = [
    { name: '运动的描述', from: 1, to: 10 },
    { name: '匀变速直线运动的研究', from: 11, to: 30 },
    { name: '相互作用——力', from: 31, to: 56 },
    { name: '运动和力的关系', from: 57, to: 75 },
  ];
  const lessons = videos.map((v) => {
    const t = v.title.replace(/^【[^】]*】\s*/, '').replace(/^\d+[.、]\s*/, '');
    const [title, sub] = t.split(/\s*[|｜]\s*/);
    return { n: v.index, title: title.trim(), sub: (sub || '').trim(), bvid: v.bvid, duration: v.duration };
  });
  const course = {
    author: owner,
    course: '高中物理必修1基础课',
    collection: '必修一系统课',
    source: 'https://space.bilibili.com/439177375/lists/177964?type=season',
    chapters,
    lessons,
  };
  fs.mkdirSync(DATA, { recursive: true });
  fs.writeFileSync(path.join(DATA, 'course.json'), JSON.stringify(course, null, 1) + '\n');
  console.log('wrote course.json:', lessons.length, 'lessons');
}

/* ---------- 校验 ---------- */
const KNOWN = new Set(['frac', 'f', 'dfrac', 'tfrac', 'sqrt', 'vec', 'bar', 'overline', 'text', 'mathrm', 'textrm', 'operatorname', 'cdot', 'times', 'le', 'leq', 'ge', 'geq', 'ne', 'neq', 'approx', 'pm', 'mp', 'Rightarrow', 'Leftrightarrow', 'to', 'propto', 'infty', 'quad', 'qquad', 'sin', 'cos', 'tan', 'cot', 'ln', 'log', 'max', 'min', 'left', 'right', 'Delta', 'theta', 'alpha', 'beta', 'gamma', 'lambda', 'mu', 'pi', 'omega', 'phi', 'varphi', 'psi']);
const STR = (v) => typeof v === 'string' && v.trim().length > 0;
const isStrArr = (v) => Array.isArray(v) && v.length > 0 && v.every(STR);
const BAD_HTML = /<\/?[a-zA-Z][^>]*>/;

function checkFormula(src, where, errs, warns) {
  const lines = Array.isArray(src) ? src : [src];
  if (!Array.isArray(src) && !STR(src)) { errs.push(`${where}: f 必须是非空字符串或字符串数组`); return; }
  lines.forEach((line) => {
    if (!STR(line)) errs.push(`${where}: f 中有空行`);
    let depth = 0;
    for (const ch of line) { if (ch === '{') depth++; else if (ch === '}') depth--; if (depth < 0) break; }
    if (depth !== 0) errs.push(`${where}: 花括号不配对 → ${line}`);
    const cmdRe = /[@\\]([a-zA-Z]+)/g;
    let m;
    while ((m = cmdRe.exec(line))) if (!KNOWN.has(m[1])) errs.push(`${where}: 未知命令 @${m[1]} → ${line}`);
    if (BAD_HTML.test(line)) errs.push(`${where}: 公式里不要写 HTML 标签 → ${line}`);
    if (/_\s|\^\s/.test(line.replace(/_\{|\^\{/g, ''))) warns.push(`${where}: 下标/上标后面有空格，建议写成 v_0 或 x_{AB} → ${line}`);
  });
}
function checkProse(text, where, errs) {
  const s = String(text);
  const n = (s.match(/\$/g) || []).length;
  if (n % 2) errs.push(`${where}: 行内公式 $ 不成对 → ${s.slice(0, 60)}`);
  if (BAD_HTML.test(s)) errs.push(`${where}: 不要写 HTML 标签 → ${s.slice(0, 60)}`);
  if (/\\(frac|times|cdot|le|ge|theta|mu|Delta|sqrt|vec|bar)\b/.test(s)) errs.push(`${where}: 出现了单反斜杠命令（JSON 里会被转义），请改用 @frac、Unicode 字符 ≤ θ μ Δ 等 → ${s.slice(0, 60)}`);
}
function checkAsk(ask, where, errs, warns) {
  if (!Array.isArray(ask) || ask.length < 2) { errs.push(`${where}: 需要 2–3 个问题（ask）`); return; }
  if (ask.length > 3) warns.push(`${where}: 问题超过 3 个`);
  ask.forEach((a, j) => {
    if (!a || !STR(a.q) || !STR(a.a)) errs.push(`${where}: 第 ${j + 1} 问缺少 q 或 a`);
    else { checkProse(a.q, `${where} 问${j + 1}`, errs); checkProse(a.a, `${where} 答${j + 1}`, errs); if (String(a.a).length < 25) warns.push(`${where} 答${j + 1} 太短（${String(a.a).length} 字）`); if (/^(什么|为什么|怎么|如何|哪|是否|如果|若|能不能|可不可以|当)/.test(a.q.trim()) === false && !/[？?]$/.test(a.q.trim())) warns.push(`${where} 问${j + 1} 不像问句 → ${String(a.q).slice(0, 30)}`); }
  });
}

function loadCourse() {
  const course = JSON.parse(fs.readFileSync(path.join(DATA, 'course.json'), 'utf8'));
  const content = {};
  const errs = [];
  const warns = [];
  const files = fs.existsSync(LESSONS) ? fs.readdirSync(LESSONS).filter((f) => /^\d{2}\.json$/.test(f)).sort() : [];
  for (const file of files) {
    const n = parseInt(file, 10);
    const where0 = `L${String(n).padStart(2, '0')}`;
    let c;
    try { c = JSON.parse(fs.readFileSync(path.join(LESSONS, file), 'utf8')); }
    catch (e) { errs.push(`${where0}: JSON 解析失败 → ${e.message}`); continue; }
    if (c.n !== n) errs.push(`${where0}: 文件里的 n=${c.n} 与文件名不一致`);
    if (!STR(c.title)) errs.push(`${where0}: 缺少 title`);
    if (!isStrArr(c.tags) || c.tags.length > 5) warns.push(`${where0}: tags 建议写 1–5 个知识点`);
    if (!STR(c.brief)) warns.push(`${where0}: 建议写 brief（一两句话说明本课解决什么问题）`);
    (c.concepts || []).forEach((x, i) => {
      if (!x || !STR(x.term) || !STR(x.text)) errs.push(`${where0} concepts[${i}]: 需要 term 和 text`);
      else checkProse(x.text, `${where0} concepts[${i}]`, errs);
      if (x && x.ask) checkAsk(x.ask, `${where0} concepts[${i}]`, errs, warns);
    });
    const fs_ = c.formulas || [];
    if (!Array.isArray(fs_)) errs.push(`${where0}: formulas 必须是数组`);
    /* 插图：内联 SVG，必须自包含（无脚本 / 事件 / 外链），id 全讲唯一，且恰好放置一处 */
    const NF = Array.isArray(fs_) ? fs_.length : 0;
    const FIGIDS = new Set();
    (c.figures || []).forEach((fg, i) => {
      const w = `${where0} 插图${i + 1}`;
      if (!fg || typeof fg !== 'object') { errs.push(`${w}: 必须是对象`); return; }
      if (!STR(fg.id) || !/^[a-z][a-z0-9-]*$/.test(fg.id)) errs.push(`${w}: id 必须是小写字母开头的 kebab-case → ${fg.id == null ? '' : fg.id}`);
      else if (FIGIDS.has(fg.id)) errs.push(`${w}: 插图 id 重复 → ${fg.id}`);
      else FIGIDS.add(fg.id);
      if (!STR(fg.title)) errs.push(`${w}: 缺少 title（图注文字）`);
      else checkProse(fg.title, `${w} title`, errs);
      /* svg = 一整张图；panels = 几块面板各一个 svg，并排显示、窄屏时上下叠放 */
      const svgs = STR(fg.svg) ? [fg.svg] : Array.isArray(fg.panels) ? fg.panels : null;
      if (!svgs || !svgs.length || !svgs.every(STR)) errs.push(`${w}: 需要 svg（字符串）或 panels（非空字符串数组）→ ${fg.id == null ? '' : fg.id}`);
      else svgs.forEach((svg, k) => {
        const s = svg.trim();
        if (!/^<svg[\s>]/i.test(s)) errs.push(`${w}: svg 必须以 <svg 开头`);
        else if (!/<\/svg>$/i.test(s)) errs.push(`${w}: svg 必须以 </svg> 结尾`);
        if (!/viewBox\s*=/i.test(s)) errs.push(`${w}: svg 必须写 viewBox（图随卡片宽度缩放）`);
        if (/<script/i.test(s)) errs.push(`${w}: svg 不得含 <script`);
        if (/\son[a-z]+\s*=/i.test(s)) errs.push(`${w}: svg 不得含 on*= 事件属性`);
        if (/(xlink:)?href\s*=\s*['"]\s*https?:/i.test(s)) errs.push(`${w}: svg 不得引用外部 http 链接`);
        if (/javascript\s*:/i.test(s)) errs.push(`${w}: svg 不得含 javascript: 协议`);
        if (/<(image|iframe|foreignobject|embed|object|use|audio|video)\b/i.test(s)) errs.push(`${w}: svg 不得含 image / iframe / foreignObject / use 等外部或嵌入式元素`);
        if (/\bid\s*=/i.test(s)) errs.push(`${w}: svg 里不要写 id（会和页面其它元素冲突）`);
        if (/\b(role|aria-label|aria-hidden)\s*=/i.test(s)) errs.push(`${w}: role / aria-* 由渲染统一注入，svg 里不要写`);
      });
      if (fg.where != null && !/^(top|end|concepts(?::\d+)?|formulas:\d+|methods:\d+|examples:\d+)$/.test(fg.where)) errs.push(`${w}: where 只能是 top / end / concepts / concepts:N / formulas:N / methods:N / examples:N → ${fg.where}`);
      else if (fg.where && /^\w+:\d+$/.test(fg.where)) {
        const k = fg.where.split(':')[0];
        const cnt = { concepts: (c.concepts || []).length, formulas: NF, methods: (c.methods || []).length, examples: (c.examples || []).length }[k];
        if (cnt != null && (+fg.where.split(':')[1] < 1 || +fg.where.split(':')[1] > cnt)) errs.push(`${w}: where 指向的 ${fg.where} 不存在（共 ${cnt} 个）`);
      }
    });
    fs_.forEach((f, i) => {
      const w = `${where0} 公式${i + 1}「${f && f.name}」`;
      if (!f || !STR(f.name)) errs.push(`${where0} 公式${i + 1}: 缺少 name`);
      checkFormula(f && f.f, w, errs, warns);
      if (!f.cond) warns.push(`${w}: 建议写 cond（适用条件/使用要点）`);
      else checkProse(f.cond, `${w} cond`, errs);
      if (f.pit) checkProse(f.pit, `${w} pit`, errs);
      if (f.ts != null && !(Number.isFinite(f.ts) && f.ts >= 0)) errs.push(`${w}: ts 必须是秒数`);
      if (f.vars && typeof f.vars === 'object') Object.values(f.vars).forEach((v) => { if (!STR(v)) errs.push(`${w}: vars 的值必须是非空字符串`); });
      checkAsk(f.ask, w, errs, warns);
      if (f.fig != null) {
        const refs = Array.isArray(f.fig) ? f.fig : [f.fig];
        if (!refs.length || !refs.every(STR)) errs.push(`${w}: fig 必须是非空字符串或字符串数组`);
        refs.forEach((id) => { if (!FIGIDS.has(id)) errs.push(`${w}: fig 引用的插图不存在 → ${id}`); });
      }
    });
    { /* 每张插图恰好放置一处：要么自带 where，要么被且仅被一条公式的 fig 引用 */
      const placed = new Map();
      (c.figures || []).forEach((fg) => { if (fg && fg.where) placed.set(fg.id, `where:${fg.where}`); });
      (Array.isArray(fs_) ? fs_ : []).forEach((f, i) => {
        const refs = f && f.fig != null ? (Array.isArray(f.fig) ? f.fig : [f.fig]) : [];
        refs.forEach((id) => {
          const prev = placed.get(id);
          if (prev && /^where:formulas:/.test(prev)) errs.push(`${where0} 公式${i + 1}: 插图 ${id} 已用 where 指向 ${prev.slice(6)}，fig 与 where 不能同时用`);
          else if (prev) errs.push(`${where0} 公式${i + 1}: 插图 ${id} 已被${prev === 'ref' ? '前面的公式引用' : 'where 占用'}，一张图只能放一处`);
          else placed.set(id, 'ref');
        });
      });
      (c.figures || []).forEach((fg, i) => { if (fg && fg.id && FIGIDS.has(fg.id) && !placed.has(fg.id)) errs.push(`${where0} 插图${i + 1}「${fg.id}」没有放置位置：写 where，或让某条公式用 fig 引用`); });
    }
    (c.methods || []).forEach((x, i) => {
      const w = `${where0} 方法${i + 1}`;
      if (!x || !STR(x.name)) errs.push(`${w}: 缺少 name`);
      if (!isStrArr(x.steps)) errs.push(`${w}: steps 必须是非空字符串数组`);
      else x.steps.forEach((s) => checkProse(s, `${w} step`, errs));
      if (x.when) checkProse(x.when, `${w} when`, errs);
      if (x.note) checkProse(x.note, `${w} note`, errs);
    });
    (c.examples || []).forEach((x, i) => {
      const w = `${where0} 例题${i + 1}`;
      if (!x || !STR(x.q)) errs.push(`${w}: 缺少 q`);
      else checkProse(x.q, `${w}`, errs);
      (x.keys || []).forEach((s) => checkProse(s, `${w} key`, errs));
      if (!STR(x.ans)) errs.push(`${w}: 缺少 ans`);
      else checkProse(x.ans, `${w} ans`, errs);
    });
    (c.pitfalls || []).forEach((p, i) => { if (!STR(p)) errs.push(`${where0} pitfalls[${i}]: 必须是非空字符串`); else checkProse(p, `${where0} pitfalls[${i}]`, errs); });
    (c.moments || []).forEach((x, i) => { if (!x || !STR(x.label) || !Number.isFinite(x.t)) errs.push(`${where0} moments[${i}]: 需要 label 和数值 t（秒）`); });
    if (c.note) checkProse(c.note, `${where0} note`, errs);
    if (!fs_.length && !(c.concepts || []).length) errs.push(`${where0}: formulas 和 concepts 至少要有一个`);
    if (!(c.formulas || []).some((f) => f.ask) && !(c.concepts || []).some((x) => x.ask)) errs.push(`${where0}: 没有任何苏格拉底提问`);
    if (c.brief) checkProse(c.brief, `${where0} brief`, errs);
    content[n] = c;
  }
  return { course, content, errs, warns, files };
}

const { course, content, errs, warns, files } = loadCourse();

/* ---------- 公式编译自检：每条公式与每个 $…$ 都必须能在 tex.js 里限时编译 ----------
   tex.js 曾对普通字母 / 希腊字母死循环，页面在浏览器里直接卡死，而构建仍报 0 错误。 */
{
  const ctx = { console };
  ctx.window = ctx; ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(ROOT, 'tex.js'), 'utf8'), ctx);
  const probe = (where, src) => {
    try {
      const html = vm.runInContext(`Tex.compile(${JSON.stringify(String(src))})`, ctx, { timeout: 1000 });
      if (typeof html !== 'string' || !html.trim()) errs.push(`${where}: 编译结果为空 → ${String(src).slice(0, 40)}`);
      else if (html.length > 60 * String(src).length + 200) errs.push(`${where}: 编译结果异常膨胀（疑似死循环）→ ${String(src).slice(0, 40)}`);
    } catch (e) { errs.push(`${where}: 公式编译失败（${e.message}）→ ${String(src).slice(0, 40)}`); }
  };
  for (const n of Object.keys(content)) {
    const c = content[n];
    const L = `L${String(n).padStart(2, '0')}`;
    (c.formulas || []).forEach((f, i) => (Array.isArray(f.f) ? f.f : [f.f]).forEach((line, k) => probe(`${L} 公式${i + 1} 第 ${k + 1} 行`, line)));
    const texts = [];
    (c.concepts || []).forEach((x) => { texts.push(x.term, x.text); (x.ask || []).forEach((a) => texts.push(a.q, a.a)); });
    (c.formulas || []).forEach((x) => { texts.push(x.cond || '', x.pit || ''); (x.ask || []).forEach((a) => texts.push(a.q, a.a)); });
    (c.methods || []).forEach((x) => texts.push(...(x.steps || []), x.when || '', x.note || ''));
    (c.examples || []).forEach((x) => texts.push(x.q, x.ans, ...(x.keys || [])));
    texts.push(...(c.pitfalls || []), c.note || '', c.brief || '');
    texts.forEach((t) => { for (const m of String(t).matchAll(/\$([^$]+)\$/g)) probe(`${L} 行内公式`, m[1]); });
  }
}
if (errs.length) { console.error(`\n✗ ${errs.length} 个错误：`); errs.forEach((e) => console.error('  - ' + e)); }
if (warns.length) { console.warn(`\n⚠ ${warns.length} 个提醒：`); warns.forEach((w) => console.warn('  - ' + w)); }
const missing = course.lessons.filter((l) => !content[l.n]).map((l) => l.n);
console.log(`\n课程 ${course.lessons.length} 课，已收录 ${files.length} 课${missing.length ? `，缺：${missing.join(',')}` : ''}`);
const stats = { formulas: 0, ask: 0, figs: 0 };
Object.values(content).forEach((c) => { stats.formulas += (c.formulas || []).length; (c.formulas || []).forEach((f) => { stats.ask += (f.ask || []).length; }); (c.concepts || []).forEach((x) => { stats.ask += (x.ask || []).length; }); stats.figs += (c.figures || []).length; });
console.log(`公式 ${stats.formulas} 条，提问 ${stats.ask} 个${stats.figs ? `，插图 ${stats.figs} 张` : ''}`);
if (errs.length) process.exitCode = 1;
if (args.includes('--check') || errs.length) { if (args.includes('--check')) process.exit(process.exitCode || 0); }

/* ---------- 打包 ---------- */
if (!args.includes('--check') && !errs.length) {
  const read = (f) => fs.readFileSync(path.join(ROOT, f), 'utf8');
  const tpl = read('template.html');
  const html = tpl
    .replace('{{SOURCE}}', course.source)
    .replace('{{AUTHOR}}', course.author)
    .replace('{{COURSE}}', course.course)
    .replace('{{COUNT}}', String(course.lessons.length))
    .replace('/*{{CSS}}*/', () => read('style.css'))
    .replace('/*{{COURSE}}*/', () => 'window.COURSE = ' + JSON.stringify({ ...course, content }) + ';')
    .replace('/*{{TEX}}*/', () => read('tex.js'))
    .replace('/*{{APP}}*/', () => read('app.js'));
  /* 打包后自检：每个 <script> 块必须能通过语法编译（原管线 app.js 曾有多余括号，页面只剩空壳而构建仍报 0 错误） */
  const blocks = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  const scriptErrs = [];
  blocks.forEach((code, i) => { try { new vm.Script(code, { filename: `script#${i + 1}` }); } catch (e) { scriptErrs.push(`script#${i + 1}: ${e.message}`); } });
  if ((html.match(/<\/script/g) || []).length !== (tpl.match(/<\/script/g) || []).length) scriptErrs.push('脚本内容里出现了 </script，会把 HTML 截断');
  if (scriptErrs.length) { console.error(`\n✗ ${scriptErrs.length} 个脚本语法错误（未写出文件）：`); scriptErrs.forEach((e) => console.error('  - ' + e)); process.exitCode = 1; }
  else {
  const out = path.join(ROOT, '..', '必修二公式手册.html');
  fs.writeFileSync(out, html);
  console.log(`已生成 ${out}（${(Buffer.byteLength(html) / 1024).toFixed(0)} KB）· 脚本 ${blocks.length} 块语法通过`);
  }
}
