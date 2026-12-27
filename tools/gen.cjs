#!/usr/bin/env node
// 刷新工作台 index.html 里的两段数据（幂等，每次发布前跑）：
//   PLAN      数学「今日一讲」的推荐顺序（按期末优先级）——来自 必修一通关手册 的 course.json
//   PROGRESS  三科进度卡片——数手册目录里的讲义文件、词汇 src 的天数
// 用法：node tools/gen.cjs
const fs = require('fs');
const path = require('path');
const ROOT = path.resolve(__dirname, '..');
const p = (x) => path.join(ROOT, x);
const rd = (x) => fs.readFileSync(p(x), 'utf8');

function handbook(dir) {
  const c = JSON.parse(rd(dir + '/src/data/course.json'));
  const ld = p(dir + '/src/data/lessons');
  const ready = fs.existsSync(ld) ? fs.readdirSync(ld).filter((f) => /^\d{2}\.json$/.test(f)).map((f) => +f.slice(0, 2)) : [];
  let formulas = 0, ask = 0;
  for (const n of ready) {
    const j = JSON.parse(rd(dir + '/src/data/lessons/' + String(n).padStart(2, '0') + '.json'));
    formulas += (j.formulas || []).length;
    (j.formulas || []).forEach((f) => { ask += (f.ask || []).length; });
    (j.concepts || []).forEach((x) => { ask += (x.ask || []).length; });
  }
  return { total: c.lessons.length, ready, formulas, ask, lessons: c.lessons };
}

const MA = '资料库/数学/必修一通关手册';
const MA2 = '资料库/数学/必修二通关手册';
const MA2MAP = '资料库/数学/必修二知识导图';
const PH = '资料库/物理/必修二公式手册';
const ma = handbook(MA);
const ph = handbook(PH);

// 期末优先级：三角函数 → 指数与对数 → 函数性质 → 幂指对函数 → 集合与逻辑 → 不等式 → 函数应用 → 初高衔接 → 期末串讲
const ORDER = [20, 21, 22, 23, 24, 25, 11, 12, 13, 14, 15, 16, 17, 18, 19, 3, 4, 5, 6, 7, 8, 10, 26, 1, 2, 9, 27, 28];
const byN = {};
ma.lessons.forEach((m) => { byN[m.n] = m; });
const PLAN = ORDER.filter((n) => byN[n]).map((n) => ({ n, title: byN[n].title, dur: byN[n].duration || 0, ready: ma.ready.includes(n) }));

const srcDir = p('资料库/英语/词汇/高频/src');
const days = fs.existsSync(srcDir) ? fs.readdirSync(srcDir).filter((f) => /^day\d+\.txt$/.test(f)).length : 0;
const tsv = p('资料库/英语/词汇/高频/高考高频词1500.tsv');
const words = fs.existsSync(tsv) ? Math.max(0, rd('资料库/英语/词汇/高频/高考高频词1500.tsv').split('\n').filter((l) => l.trim()).length - 1) : 0;

const now = new Date();
const pad = (x) => String(x).padStart(2, '0');
const generated = pad(now.getMonth() + 1) + '-' + pad(now.getDate()) + ' ' + pad(now.getHours()) + ':' + pad(now.getMinutes());
const PROGRESS = {
  generated,
  subjects: [
    { k: 'en', name: '英语', goal: '期末 70 · 学期末 90',
      status: `高考高频词已整理 ${days} 天（${words} 词，目标 30 天）。从 Day 1 开始按顺序背，Anki 复习每天清零；精听与阅读按执行手册的步骤做。`,
      metrics: [[String(words), '已整理词'], [days + '/30', '词表天数']],
      links: [['词表', '资料库/英语/词汇/高频/高考高频词1500-词表.md'], ['执行手册', '01-英语执行手册.html']] },
    { k: 'ma', name: '数学', goal: '期末 90 · 学期末 110',
      status: `必修一通关手册（苏教版 × 一数）：${ma.ready.length}/${ma.total} 讲讲义就绪，${ma.formulas} 条公式、${ma.ask} 个提问。未就绪的讲先看视频和加餐，例题出来再回来做。必修二知识导图（数学 × 物理）已上线，预习必修二前先看导图。`,
      metrics: [[ma.ready.length + '/' + ma.total, '讲义就绪'], [String(ma.ask), '个提问']],
      links: [['通关手册', MA + '/必修一通关手册.html'], ['预习手册（必修二）', MA2 + '/必修二通关手册.html'], ['必修二知识导图', MA2MAP + '/必修二知识导图.html'], ['执行手册', '02-数学执行手册.html']] },
    { k: 'ph', name: '物理', goal: '期末 70 · 学期末 90',
      status: `必修二公式手册：${ph.ready.length}/${ph.total} 讲完成，${ph.formulas} 条公式、${ph.ask} 个提问。每天 1 个模型 3 题 + 当章公式默写；用「随机一问」自测。`,
      metrics: [[ph.ready.length + '/' + ph.total, '讲已完成'], [String(ph.formulas), '条公式']],
      links: [['公式手册', PH + '/必修二公式手册.html'], ['执行手册', '03-物理执行手册.html']] },
  ],
};

let html = rd('index.html');
const splice = (text, tag, code) => {
  const a = text.indexOf('/*' + tag + '-START*/'), b = text.indexOf('/*' + tag + '-END*/');
  if (a < 0 || b < 0) throw new Error('index.html 缺少标记 ' + tag);
  return text.slice(0, a + ('/*' + tag + '-START*/').length) + '\n' + code + '\n' + text.slice(b);
};
html = splice(html, 'PLAN', 'const PLAN = ' + JSON.stringify(PLAN) + ';\nconst MA_HREF = ' + JSON.stringify(MA + '/必修一通关手册.html') + ';');
html = splice(html, 'PROGRESS', 'const PROGRESS = ' + JSON.stringify(PROGRESS) + ';');
fs.writeFileSync(p('index.html'), html);
console.log(`index.html 数据已更新：数学 ${ma.ready.length}/${ma.total}（${ma.formulas} 公式 / ${ma.ask} 问），物理 ${ph.ready.length}/${ph.total}（${ph.formulas} 公式 / ${ph.ask} 问），英语 ${days} 天 / ${words} 词`);
