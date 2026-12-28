/* app.js — 必修一通关手册（苏教版 · 配套一数视频）：路由、侧栏导航、搜索、进度、渲染 */
(function () {
  'use strict';
  const C = window.COURSE;
  const META = C.lessons || [];
  const CONTENT = C.content || {};
  const CHAPTERS = C.chapters || [];
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const esc = (t) => String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const strip = (t) => String(t == null ? '' : t).replace(/\$([^$]+)\$/g, '$1').replace(/\*\*/g, '');
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* ignore */ } },
  };
  const K = { done: 'sx1.done', theme: 'sx1.theme', closed: 'sx1.closed', wrong: 'sx1.wrong', nav: 'sx1.nav', sbw: 'handbook.sbw' };

  const state = {
    n: 0, // 0 = 总览
    done: new Set(store.get(K.done, [])),
    closed: new Set(store.get(K.closed, [])),
    wrong: new Set(store.get(K.wrong, [])),   // 错题本：'讲号-例号'
    query: '',
  };

  /* 目录显隐：窄屏是抽屉（nav-open），桌面是折叠（nav-closed，存 localStorage） */
  const isNarrow = () => window.matchMedia('(max-width: 980px)').matches;
  const syncMenuBtn = () => { const m = $('#menu'); if (m) m.setAttribute('aria-expanded', String(isNarrow() ? document.body.classList.contains('nav-open') : !document.body.classList.contains('nav-closed'))); };
  const SB_DEF = 292, SB_MIN = 220;
  const sbMax = () => Math.max(SB_MIN, Math.min(480, Math.round(window.innerWidth * 0.45)));
  function applySbw(w, save) {
    const v = Math.round(Math.min(sbMax(), Math.max(SB_MIN, Number(w) || SB_DEF)));
    document.documentElement.style.setProperty('--sidebar-w', v + 'px');
    const h = $('#sb-resize');
    if (h) h.setAttribute('aria-valuenow', String(v));
    if (save) store.set(K.sbw, v);
    return v;
  }

  /* ---------- 文本 → HTML：$...$ 行内公式、**粗体** ---------- */
  function md(text, tf) {
    if (!text) return '';
    return String(text).split(/\$([^$]+)\$/g).map((part, i) => (i % 2 ? `<span class="im">${Tex.compile(part)}</span>` : (tf ? tf(esc(part)) : esc(part)))).join('').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');
  }

  /* ---------- 变量含义表 ---------- */
  const MEAN = {};   // 数学手册不预设符号含义，每条公式的 vars 必须写全
  function normKey(k) { return String(k).replace(/[{}]/g, '').replace(/\\(theta|alpha|beta|gamma|lambda|mu|Delta)/g, (_, n) => Tex.GREEK[n]).replace(/@(theta|alpha|beta|gamma|lambda|mu|Delta)/g, (_, n) => Tex.GREEK[n]).replace(/\s+/g, ''); }
  function meaningOf(key, overrides) {
    if (overrides && overrides[key] != null) return overrides[key];
    const noSup = key.replace(/\^[^_]*$/, '');           // v_船^2 先按 v_船 找 vars 里的解释
    if (overrides && noSup !== key && overrides[noSup] != null) return overrides[noSup];
    const base = key.replace(/[₀-₉0-9]+$/g, '').replace(/_[^_]*$/g, '').replace(/\^[^*]*$/g, '').replace(/[\u0304]/g, '');
    return MEAN[key] != null ? MEAN[key] : MEAN[base] != null ? MEAN[base] : null;
  }
  function varsHTML(syms, overrides) {
    const keys = [];
    for (const k of syms) {                                // 只差上标的符号（v 与 v^2）在图例里合并为一条
      const kk = k.replace(/\^[^_]*$/, '');
      if (!keys.includes(kk)) keys.push(kk);
    }
    const ov = {};
    if (overrides) for (const k of Object.keys(overrides)) ov[normKey(k)] = overrides[k];
    const shown = keys.filter((k) => /^[\u0370-\u03ffA-Za-zΔ\u0304]/.test(k)).map((k) => ({ k, m: meaningOf(k, ov) })).filter((o) => o.m);
    if (!shown.length) return '';
    const brace = (k) => k.replace(/_(?!\{)([^\s_^{}]+)(?=\^|$)/, '_{$1}');   // 图例里 v_min、v_y0 这类多字符下标要整体进下标
    return `<div class="fvars">${shown.map((o) => `<span><i>${Tex.compile(brace(o.k))}</i>${esc(o.m)}</span>`).join('')}</div>`;
  }

  /* ---------- 工具 ---------- */
  const byN = {};
  META.forEach((m) => { byN[m.n] = m; });
  const chapOf = (n) => CHAPTERS.find((c) => n >= c.from && n <= c.to) || CHAPTERS[0];
  const fmtTime = (sec) => { sec = Math.max(0, Math.floor(sec || 0)); const m = Math.floor(sec / 60); const s = sec % 60; return `${m}:${String(s).padStart(2, '0')}`; };
  const fmtDur = (sec) => { const m = Math.round((sec || 0) / 60); return `${Math.floor(m / 60) ? Math.floor(m / 60) + ' 小时 ' : ''}${m % 60} 分钟`; };
  const videoURL = (bvid, t) => `https://www.bilibili.com/video/${bvid}/${t ? '?t=' + Math.floor(t) : ''}`;
  function tsHTML(ts, n) {
    if (ts == null) return '';
    const m = byN[n];
    return `<div class="tlink"><a href="${videoURL(m.bvid, ts)}" target="_blank" rel="noopener">老师在 ${fmtTime(ts)} 讲到这里</a></div>`;
  }

  /* ---------- 侧栏 ---------- */
  const HOME_IC = '<svg class="nav-ic" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 3.5h4a2 2 0 0 1 1.5.7 2 2 0 0 1 1.5-.7h4v9h-4a1.5 1.5 0 0 0-1.5 1.1A1.5 1.5 0 0 0 6.5 12.5h-4z"/><path d="M8 4.2v9.4"/></svg>';
  const CARET_IC = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 6.2 8 9.8l3.5-3.6"/></svg>';
  function renderNav() {
    const q = state.query.trim().toLowerCase();
    const nav = $('#nav');
    if (q) { nav.innerHTML = resultsHTML(q); return; }
    nav.innerHTML = `<div class="nav-home${state.n ? '' : ' active'}" data-go="home">${HOME_IC}<span>知识总览</span></div>` + CHAPTERS.map((c, ci) => {
      const items = META.filter((m) => m.n >= c.from && m.n <= c.to);
      const done = items.filter((m) => state.done.has(m.n)).length;
      return `<div class="chap${state.closed.has(ci) ? ' closed' : ''}" style="--chc:var(--ch${ci + 1})">
        <button class="chead" data-chap="${ci}"><span class="caret" aria-hidden="true">${CARET_IC}</span><span class="ctitle">${esc(c.name)}</span><span class="cc">${done}/${items.length}</span></button>
        <div class="items">${items.map((m) => `<div class="litem${state.n === m.n ? ' active' : ''}${state.done.has(m.n) ? ' done' : ''}" data-n="${m.n}" title="${esc(m.title)}${m.sub ? ' · ' + esc(m.sub) : ''}"><span class="no">${m.n}</span><span class="tt">${esc(m.title)}</span><span class="dn">${state.done.has(m.n) ? '✓' : ''}</span></div>`).join('')}</div>
      </div>`;
    }).join('');
  }
  function renderProgress() {
    const d = state.done.size;
    $('#progress > i').style.width = (META.length ? (d / META.length) * 100 : 0) + '%';
    $('#progtext span').textContent = `已掌握 ${d} / ${META.length} 课`;
  }

  /* ---------- 搜索 ---------- */
  const INDEX = [];
  function buildIndex() {
    META.forEach((m) => {
      const c = CONTENT[m.n];
      if (!c) return;
      INDEX.push({ n: m.n, kind: '课题', title: m.title, text: `${m.title} ${m.sub || ''} ${(c.tags || []).join(' ')} ${strip(c.brief)}`, anchor: '' });
      (c.concepts || []).forEach((x, i) => {
        INDEX.push({ n: m.n, kind: '概念', title: x.term, text: x.term + ' ' + strip(x.text).replace(/\s*\n\s*/g, ' '), anchor: `c-${i + 1}` });
        (x.ask || []).forEach((a, j) => INDEX.push({ n: m.n, kind: '提问', title: strip(a.q), text: strip(a.q) + ' ' + strip(a.a), anchor: `c-${i + 1}-q${j + 1}` }));
      });
      (c.formulas || []).forEach((f, i) => {
        const lines = Array.isArray(f.f) ? f.f : [f.f];
        INDEX.push({ n: m.n, kind: '公式', title: f.name, text: `${f.name} ${lines.map(Tex.plain).join(' ')} ${strip(f.cond || '')} ${strip(f.pit || '')}`, anchor: `f-${i + 1}` });
        (f.ask || []).forEach((a, j) => INDEX.push({ n: m.n, kind: '提问', title: strip(a.q), text: strip(a.q) + ' ' + strip(a.a), anchor: `f-${i + 1}-q${j + 1}` }));
      });
      (c.methods || []).forEach((x, i) => INDEX.push({ n: m.n, kind: '方法', title: x.name, text: `${x.name} ${strip(x.when || '')} ${(x.steps || []).map(strip).join(' ')} ${strip(x.note || '')}`, anchor: `m-${i + 1}` }));
      (c.pitfalls || []).forEach((p, i) => INDEX.push({ n: m.n, kind: '易错', title: '易错点', text: strip(p), anchor: `pit-${i}` }));
      (c.examples || []).forEach((x, i) => INDEX.push({ n: m.n, kind: '例题', title: '课堂例题', text: strip(x.q), anchor: `ex-${i}` }));
      (c.figures || []).forEach((fg) => INDEX.push({ n: m.n, kind: '插图', title: fg.title, text: fg.title + ' ' + String(fg.svg).replace(/<(path|line|polyline|polygon|circle|rect)\b[^>]*\/>/g, ' ').replace(/<[^>]*>/g, ' '), anchor: `fig-${fg.id}` }));
    });
  }
  function hl(text, q) {
    return esc(text).replace(new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), (m) => `<mark>${m}</mark>`);
  }
  function resultsHTML(q) {
    const words = q.split(/\s+/).filter(Boolean);
    const hits = [];
    for (const it of INDEX) {
      const hay = (it.title + ' ' + it.text + ' 第' + it.n + '课').toLowerCase();
      if (!words.every((w) => hay.includes(w))) continue;
      hits.push(it);
      if (hits.length >= 80) break;
    }
    if (!hits.length) return `<div id="results"><div class="rh">没有找到“${esc(q)}”</div><div class="empty">试试知识点、公式名或讲名，例如“基本不等式”“单调性”“诱导公式”</div></div>`;
    return `<div id="results"><div class="rh">${hits.length >= 80 ? '80+' : hits.length} 条结果 · 点击跳转</div>${hits.map((it) => {
      const c = chapOf(it.n);
      let snip = it.text;
      const pos = snip.toLowerCase().indexOf(words[0]);
      if (pos > 40) snip = '…' + snip.slice(pos - 20);
      snip = snip.slice(0, 110) + (snip.length > 110 ? '…' : '');
      return `<div class="res" data-n="${it.n}" data-anchor="${it.anchor}" style="--chc:var(--ch${CHAPTERS.indexOf(c) + 1})"><div class="rt"><em>${it.n}</em><span class="rtt">${hl(it.title.slice(0, 40), q)}</span><span class="kind">${it.kind}</span></div><div class="rs">${hl(snip, q)}</div></div>`;
    }).join('')}</div>`;
  }

  /* ---------- 课内各段 ---------- */
  function askHTML(a, j, id) {
    return `<details class="ask" id="${id}-q${j + 1}"><summary><span class="qn">问 ${j + 1}</span><span class="qt">${md(a.q)}</span><span class="cv">▶</span></summary><div class="ans"><span class="lb">思路</span>${md(a.a)}</div></details>`;
  }
  /* ---------- 核心概念卡：术语在左、要点在右；要点一行一个，首条是主句，**关键词**高亮，→ 标出因果 ----------
     text 里的 \n 是手写的分行；没有 \n 的旧内容按句号 / 分号拆成一行一个要点（句末标点去掉，列表不句号） */
  function pointsOf(text) {
    const t = String(text || '');
    const parts = /\n/.test(t) ? t.split('\n') : (t.match(/[^。；]+[。；]?/g) || []);
    return parts.map((s) => s.trim().replace(/[。；]$/, '')).filter(Boolean);
  }
  function conceptHTML(x, i) {
    const pts = pointsOf(x.text).map((p, j) => `<li${j ? '' : ' class="lead"'}>${md(p, (s) => s.replace(/→/g, '<span class="ar">→</span>'))}</li>`).join('');
    const asks = (x.ask || []).map((a, j) => `<details class="ask cask" id="c-${i + 1}-q${j + 1}"><summary><span class="qn">想</span><span class="qt">${md(a.q)}</span><span class="cv">▶</span></summary><div class="ans"><span class="lb">答</span>${md(a.a)}</div></details>`).join('');
    return `<div class="concept" id="c-${i + 1}"><div class="ct"><span class="no">${i + 1}</span><b>${esc(x.term)}</b></div><div class="cb"><ul class="pts">${pts}</ul>${asks}</div></div>`;
  }
  /* ---------- 插图：讲义 JSON 里的内联 SVG，编号按 figures 数组顺序 ---------- */
  function figureHTML(fg, num) {
    const label = esc(`图 ${num}　${fg.title}`);
    const svg = String(fg.svg).replace(/^<svg\b/i, (m) => `${m} role="img" aria-label="${label}"`);
    return `<figure class="fig" id="fig-${fg.id}">${svg}<figcaption>图 ${num}　${esc(fg.title)}</figcaption></figure>`;
  }
  function formulaHTML(f, i, n, figs) {
    const syms = [];
    const lines = (Array.isArray(f.f) ? f.f : [f.f]).map((line) => Tex.compile(String(line).split(/\s*@\s*$/).join(''), syms));
    const body = lines.map((l) => `<span class="line">${l}</span>`).join('');
    const asks = (f.ask || []).map((a, j) => askHTML(a, j, `f-${i + 1}`)).join('');
    return `<article class="fcard" id="f-${i + 1}">
      <div class="fhead"><span class="fidx">公式 ${i + 1}</span><span class="fname">${esc(f.name)}</span>${f.unit ? `<span class="unit">单位：<b>${esc(f.unit)}</b></span>` : ''}</div>
      <div class="fml">${body}</div>
      ${figs && figs.length ? figs.map((o) => figureHTML(o.fg, o.num)).join('') : ''}
      ${varsHTML(syms, f.vars)}
      ${f.cond ? `<p class="fcond"><b>适用条件</b>${md(f.cond)}</p>` : ''}
      ${asks ? `<div class="asks"><div class="ah">苏格拉底之问</div>${asks}</div>` : ''}
      ${f.pit ? `<p class="pit"><b>易错</b>${md(f.pit)}</p>` : ''}
      ${tsHTML(f.ts, n)}
    </article>`;
  }
  function methodHTML(x, i, n) {
    return `<div class="method" id="m-${i + 1}"><h3>${esc(x.name)}${x.src ? `<span class="src">${esc(x.src)}</span>` : ''}</h3>${x.when ? `<div class="when">${md(x.when)}</div>` : ''}${x.steps && x.steps.length ? `<ol>${x.steps.map((s) => `<li>${md(s)}</li>`).join('')}</ol>` : ''}${x.note ? `<div class="note">${md(x.note)}</div>` : ''}${tsHTML(x.ts, n)}</div>`;
  }
  /* ---------- 例题答案重排：先在源串上拆行，再逐段走原来的 md() 编译 ----------
     「答案」标签独立成行；正文优先按 (1)(2)／（1）（2） 标记拆行（标记保留），
     没有标记就按全角分号「；」拆行，拆不出 ≥ 2 行保持一段；
     拆出多行且原文没有 (N) 标记时加 ①②③ 小序号；
     行内再按全角逗号切成不可分割小块（inline-block），换行只发生在块与块之间，
     公式链不会被从中间截断；扫描时跳过 $…$，公式内部的分隔符一律不算。 */
  function answerHTML(src) {
    if (!src) return '';
    const s = String(src);
    /* 记录每个字符是否处在 $…$ 行内公式里（$ 数量由构建校验保证成对） */
    const inside = new Array(s.length).fill(false);
    let math = false;
    for (let i = 0; i < s.length; i++) { if (s[i] === '$') math = !math; inside[i] = math; }
    /* 在单个片段里按分隔符切分，同样不切进 $…$ */
    const splitTop = (t, ch) => {
      const parts = [];
      let buf = '';
      let m = false;
      for (const c of t) { if (c === '$') m = !m; if (c === ch && !m) { parts.push(buf + c); buf = ''; } else buf += c; }
      parts.push(buf);
      return parts;
    };
    const balanced = (t) => ((t.match(/\$/g) || []).length % 2) === 0;
    const tidy = (t) => { t = t.trim(); return /；$/.test(t) && balanced(t) ? t.slice(0, -1).trimEnd() : t; };
    /* 1) 子问题标记：(1)(2)…／（1）（2）…，只认公式外的 */
    const marks = [];
    for (const m of s.matchAll(/[（(]\d{1,2}[)）]/g)) if (!inside[m.index]) marks.push(m.index);
    let lines;
    if (marks.length >= 2) {
      lines = [];
      let prev = 0;
      for (const end of [...marks, s.length]) { const piece = tidy(s.slice(prev, end)); if (piece) lines.push(piece); prev = end; }
    } else {
      lines = [];
      for (const raw of splitTop(s, '；')) { const piece = tidy(raw); if (piece) lines.push(piece); }
    }
    /* 2) 序号：拆出多行、原文没有 (N) 标记、且首行不是自带 ①②③ 时才加 */
    const CIRCLED = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳';
    const numbered = lines.length >= 2 && marks.length < 2 && !/^[①-⑳]/.test(lines[0]);
    const body = lines.map((line, li) => {
      const parts = splitTop(line, '，').filter((p) => p.trim().length);
      const inner = parts.length >= 2 ? parts.map((p) => `<span class="achunk">${md(p)}</span>`).join(' ') : md(line);
      return `<p class="aline">${numbered ? `<span class="anum">${CIRCLED[li] || li + 1}</span>` : ''}${inner}</p>`;
    }).join('');
    return `<span class="flb">答案</span><div class="alines">${body}</div>`;
  }
  function exampleHTML(x, i, n) {
    return `<details class="ex" id="ex-${i + 1}"><summary><span>例 ${i + 1}</span><span class="cv">▶</span></summary>${x.q ? `<div class="q">${md(x.q)}</div>` : ''}${x.keys && x.keys.length ? `<ol class="keys">${x.keys.map((s) => `<li>${md(s)}</li>`).join('')}</ol>` : ''}${x.ans ? `<div class="fa">${answerHTML(x.ans)}</div>` : ''}${tsHTML(x.ts, n)}<div class="exf"><button class="tbtn wr${state.wrong.has(n + '-' + i) ? ' on' : ''}" data-act="wrong" data-n="${n}" data-i="${i}">${state.wrong.has(n + '-' + i) ? '★ 已在错题本' : '☆ 加入错题本'}</button><span class="hint">做错或卡住就加进来，周末在总览页重做</span></div></details>`;
  }

  /* ---------- 课程页 ---------- */
  function lessonHTML(n) {
    const m = byN[n];
    const c = CONTENT[n];
    const cI = CHAPTERS.indexOf(chapOf(n));
    if (!m) return '<div class="wrap"><p>没有这一讲。</p></div>';
    const head = `<header class="lhead" style="--chc:var(--ch${cI + 1})">
      <div class="crumbs"><span class="chip">${esc(chapOf(n).name)}</span>${m.bvid ? `<span class="chip plain">配套视频 ${fmtDur(m.duration)}</span>` : ''}</div>
      <h1><span class="lnum">第 ${n} 讲</span>${esc(m.title)}${m.sub ? `<small style="font-size:15px;font-weight:500;color:var(--ink-2)">${esc(m.sub)}</small>` : ''}</h1>
      <div class="lmeta">${(c && c.tags ? c.tags : []).map((t) => `<span class="tag">${esc(t)}</span>`).join('')}<span class="sp"></span>
        ${m.bvid ? `<a class="tbtn" href="${videoURL(m.bvid)}" target="_blank" rel="noopener">▶ 去 B 站看一数的视频</a>
        <button class="tbtn" data-act="player">页内播放</button>` : ''}
        <label class="donebox" title="标记后会记录在本浏览器里"><input type="checkbox" data-act="done" ${state.done.has(n) ? 'checked' : ''}>已掌握</label>
      </div>
      ${m.bvid ? `<div class="player" hidden><iframe title="课程视频" src="https://player.bilibili.com/player.html?bvid=${m.bvid}&page=1&autoplay=0&high_quality=1&danmaku=0" allowfullscreen></iframe></div>` : ''}
      ${(m.extra || []).length ? `<div class="extra"><span class="exl">加餐</span>${m.extra.map((v) => `<a class="tbtn" href="${videoURL(v.bvid)}" target="_blank" rel="noopener">▶ ${esc(v.title)}${v.dur ? ` · ${fmtDur(v.dur)}` : ''}</a>`).join('')}</div>` : ''}
      ${c && c.brief ? `<p class="brief">${md(c.brief)}</p>` : ''}
    </header>`;
    if (!c) {
      return `<div class="wrap" style="--chc:var(--ch${cI + 1})">${head}<div class="missing">这一讲还在整理中（定时任务每轮补 3 讲），先看配套视频或学相邻讲。</div>${pagerHTML(n)}</div>`;
    }
    const fs = c.formulas || [];
    /* 插图放置：formulas:N 与公式的 fig 引用都收进对应卡片；concepts:* 收进核心概念节；其余按 where 键放置 */
    const cardFigs = {};
    const whereFigs = {};
    if ((c.figures || []).length) {
      c.figures.forEach((fg, i) => {
        const num = i + 1;
        const mw = /^formulas:(\d+)$/.exec(fg.where || '');
        if (mw) (cardFigs[+mw[1] - 1] || (cardFigs[+mw[1] - 1] = [])).push({ fg, num });
        else if (fg.where) { const key = /^concepts/.test(fg.where) ? 'concepts' : fg.where; (whereFigs[key] || (whereFigs[key] = [])).push({ fg, num }); }
      });
      fs.forEach((f, i) => {
        const refs = Array.isArray(f.fig) ? f.fig : (f.fig ? [f.fig] : []);
        refs.forEach((id) => { const k = c.figures.findIndex((g) => g.id === id); if (k >= 0) (cardFigs[i] || (cardFigs[i] = [])).push({ fg: c.figures[k], num: k + 1 }); });
      });
    }
    const figsOf = (key) => (whereFigs[key] || []).map((o) => figureHTML(o.fg, o.num)).join('');
    return `<div class="wrap" style="--chc:var(--ch${cI + 1})">${head}
      ${figsOf('top')}
      ${c.concepts && c.concepts.length ? `<section class="sec"><h2>核心概念<span class="cnt">共 ${c.concepts.length} 条</span></h2><div class="concepts">${c.concepts.map(conceptHTML).join('')}</div>${figsOf('concepts')}</section>` : ''}
      ${fs.length ? `<section class="sec" id="sec-f"><h2>公式与结论<span class="cnt">共 ${fs.length} 条 · 每条配 ${Math.min(...fs.map((f) => (f.ask || []).length))}–${Math.max(...fs.map((f) => (f.ask || []).length))} 个问题</span></h2>${fs.map((f, i) => formulaHTML(f, i, n, cardFigs[i])).join('')}</section>` : ''}
      ${c.methods && c.methods.length ? `<section class="sec" id="sec-m"><h2>方法与套路</h2>${c.methods.map((x, i) => methodHTML(x, i, n) + figsOf('methods:' + (i + 1))).join('')}</section>` : ''}
      ${c.examples && c.examples.length ? `<section class="sec" id="sec-e"><h2>例题<span class="cnt">先自己做，再展开「思路」与「解答」</span></h2>${c.examples.map((x, i) => exampleHTML(x, i, n) + figsOf('examples:' + (i + 1))).join('')}</section>` : ''}
      ${c.pitfalls && c.pitfalls.length ? `<section class="sec" id="sec-p"><h2>易错点</h2><div class="pits"><ul>${c.pitfalls.map((p, i) => `<li id="pit-${i}">${md(p)}</li>`).join('')}</ul></div></section>` : ''}
      ${c.moments && c.moments.length ? `<section class="sec" id="sec-t"><h2>视频关键时间点</h2><div class="moments">${c.moments.map((x) => `<a class="moment" href="${videoURL(m.bvid, x.t)}" target="_blank" rel="noopener"><b>${fmtTime(x.t)}</b>${esc(x.label)}</a>`).join('')}</div></section>` : ''}
      ${c.note ? `<p class="warn">${md(c.note)}</p>` : ''}
      ${figsOf('end')}
      ${pagerHTML(n)}
    </div>`;
  }
  function pagerHTML(n) {
    const prev = byN[n - 1];
    const next = byN[n + 1];
    return `<nav class="pager">
      <a href="#L${n - 1}" class="${prev ? '' : 'disabled'}"><span class="dir">← 上一讲</span><span class="pt">${prev ? '第 ' + prev.n + ' 讲 · ' + esc(prev.title) : '已经是第一讲'}</span></a>
      <a href="#L${n + 1}" class="next ${next ? '' : 'disabled'}"><span class="dir">下一讲 →</span><span class="pt">${next ? '第 ' + next.n + ' 讲 · ' + esc(next.title) : '已经是最后一讲'}</span></a>
    </nav>`;
  }

  /* ---------- 总览页 ---------- */
  function wrongHTML() {
    const items = [...state.wrong].map((k) => { const [n, i] = k.split('-').map(Number); return { n, i, x: CONTENT[n] && (CONTENT[n].examples || [])[i] }; }).filter((o) => o.x).sort((a, b) => a.n - b.n || a.i - b.i);
    if (!items.length) return '';
    return `<section class="sec" id="wrong"><h2>错题重做<span class="cnt">${items.length} 题 · 周末全部重做一遍，做对了就移除</span></h2><div class="wrlist">${items.map((o) => `<div class="writem"><a href="#L${o.n}/ex-${o.i + 1}">第 ${o.n} 讲 · 例 ${o.i + 1}</a><span>${esc(byN[o.n].title)}</span><button class="tbtn" data-act="wrong" data-n="${o.n}" data-i="${o.i}">移除</button></div>`).join('')}</div></section>`;
  }
  function legendHTML() {
    const rows = [['v', '函数 f、g 与小写量', '函数字母、参数字母'], ['F', '集合 A、B 与大写字母', '集合、点、事件名'], ['x', 'x、y、n 与数值', '自变量、项数、数值'], ['a', '虚数单位 i', '复数专用'], ['th', '角度 θ', '三角函数、旋转角'], ['k', '参数 λ、μ、k', '系数、待定常数']];
    return `<div class="lg-grid">${rows.map(([k, a, b]) => `<div><span class="sym c-${k}">${k === 'th' ? 'θ' : k === 'k' ? 'λ' : k}</span><div>${a}<small>${b}</small></div></div>`).join('')}</div>`;
  }
  function overviewHTML() {
    const stats = [META.length, '讲', countAll('formulas'), '条公式', countAll('ask'), '个问题', state.done.size, '已掌握'];
    const tableRows = CHAPTERS.map((c, ci) => {
      const ms = META.filter((m) => m.n >= c.from && m.n <= c.to);
      const rows = ms.filter((m) => CONTENT[m.n]).map((m) => (CONTENT[m.n].formulas || []).map((f, i) => `<tr data-n="${m.n}" data-anchor="f-${i + 1}"><td class="no">${m.n}</td><td class="nm">${esc(f.name)}</td><td class="f">${Tex.compile(String(Array.isArray(f.f) ? f.f[0] : f.f))}${Array.isArray(f.f) && f.f.length > 1 ? ' …' : ''}</td><td class="cnt">${(f.ask || []).length} 问</td></tr>`).join('')).join('');
      return `<section class="sec" style="--chc:var(--ch${ci + 1})"><h2>${esc(c.name)}<span class="cnt">第 ${c.from}–${c.to} 讲</span></h2><table class="tbl"><thead><tr><th>讲</th><th>公式 / 结论</th><th>表达式</th><th></th></tr></thead><tbody>${rows || '<tr><td colspan="4" style="color:var(--ink-3)">整理中</td></tr>'}</tbody></table></section>`;
    }).join('');
    return `<div class="wrap">
      <div class="hero">
        <div class="kicker" style="font-size:12px;letter-spacing:.14em;color:var(--ink-3);font-weight:600">高中数学 · 苏教版必修第一册 · 配套 B 站「一数」</div>
        <h1>${esc(C.title)}</h1>
        <p>按苏教版必修第一册的章节顺序，把一数的视频拆成 ${META.length} 讲：先看视频，再回到这里回答公式下面的问题、做例题。每讲 = 配套视频 + 知识清单 + 公式与提问 + 题型套路 + 例题，答得上来、做得出来才算掌握。</p>
        <div class="src">视频来源：<a href="https://space.bilibili.com/14229967" target="_blank" rel="noopener">B 站 UP 主「一数」· 高中数学大合集</a> · 章节顺序以苏教版教材为准，视频按知识点对应</div>
        <div class="stats">${[0, 1, 2, 3].map((i) => `<div class="stat"><b>${stats[i * 2]}</b><span>${stats[i * 2 + 1]}</span></div>`).join('')}</div>
      </div>
      <section class="sec"><h2>怎么用</h2><div class="howto">
        <div class="card"><b>① 先看视频</b>每讲顶部是配套视频（基础必看，「加餐」是中档题型）。看的时候暂停跟算，不要只看不动笔。</div>
        <div class="card"><b>② 再答问题</b>回到本讲，遮住答案回答公式下面两三个问题；答不上来就回看视频对应部分。</div>
        <div class="card"><b>③ 例题先做</b>每道例题先遮住解答自己写，写完再对照「思路」；卡住的题点「加入错题本」，周末在总览页重做，做对了再移除。</div>
        <div class="card"><b>④ 先易后难</b>期末冲刺顺序：三角函数（分值最大、最公式化）→ 指数与对数 → 函数性质 → 集合与逻辑 → 不等式 → 函数应用。</div>
      </div></section>
      ${wrongHTML()}
      <section class="sec"><h2>颜色图例</h2>${legendHTML()}</section>
      <section class="sec"><h2>${CHAPTERS.length} 章速览</h2><div class="chcard">${CHAPTERS.map((c, ci) => `<a href="#L${c.from}" style="--chc:var(--ch${ci + 1})"><b>${esc(c.name)}</b><span>第 ${c.from}–${c.to} 讲 · 已掌握 ${META.filter((m) => m.n >= c.from && m.n <= c.to && state.done.has(m.n)).length} / ${c.to - c.from + 1}</span></a>`).join('')}</div></section>
      <section class="sec"><h2>公式速查<span class="cnt">点击任意一行跳到对应讲解</span></h2><p class="lead">全手册共 ${countAll('formulas')} 条公式与结论、${countAll('ask')} 个问题。</p></section>
      ${tableRows}
    </div>`;
  }
  function countAll(key) {
    let k = 0;
    Object.keys(CONTENT).forEach((n) => {
      if (key === 'ask') (CONTENT[n].formulas || []).forEach((f) => { k += (f.ask || []).length; });
      else k += (CONTENT[n][key] || []).length;
    });
    return k;
  }

  /* ---------- 路由 ---------- */
  function render() {
    const main = $('#main');
    const layout = $('#layout');
    const hash = location.hash.replace(/^#\/?/, '');
    const mm = /^L(\d+)(?:\/([a-z0-9-]+))?$/i.exec(hash);
    if (!hash || hash === 'home') state.n = 0;
    else if (mm && byN[+mm[1]]) state.n = +mm[1];
    else { state.n = 0; }
    const cI = state.n ? CHAPTERS.indexOf(chapOf(state.n)) : 1;
    layout.style.setProperty('--chc', `var(--ch${cI + 1})`);
    main.innerHTML = state.n ? lessonHTML(state.n) : overviewHTML();
    $('#where').textContent = state.n ? `第 ${state.n} 讲 · ${byN[state.n].title}` : '知识总览';
    $('#rand').hidden = !INDEX.some((x) => x.kind === '公式');
    renderNav();
    renderProgress();
    document.title = state.n ? `第 ${state.n} 讲 ${byN[state.n].title} · ${C.title}` : C.title;
    document.body.classList.remove('nav-open');
    const anchor = mm && mm[2] ? document.getElementById(mm[2]) : null;
    if (anchor) { requestAnimationFrame(() => { anchor.scrollIntoView({ block: 'center' }); anchor.classList.add('flash'); setTimeout(() => anchor.classList.remove('flash'), 1700); if (anchor.tagName === 'DETAILS') anchor.open = true; }); }
    else window.scrollTo(0, 0);
    // 展开全部答案的状态延续
    $$('.ask', main).forEach((d) => { d.open = state.openAll; });
  }
  function go(n, anchor) {
    location.hash = anchor ? `#L${n}/${anchor}` : n ? `#L${n}` : '#home';
    if (state.n === n && anchor) render();
  }

  /* ---------- 随机一问 ---------- */
  function randomAsk() {
    const pool = [];
    META.forEach((m) => (CONTENT[m.n] && CONTENT[m.n].formulas || []).forEach((f, i) => { if ((f.ask || []).length) pool.push({ n: m.n, f, i }); }));
    if (!pool.length) return;
    const pick = pool[Math.floor(Math.random() * pool.length)];
    const modal = $('#modal');
    $('.box', modal).innerHTML = `<div class="bar"><button class="tbtn" data-act="rand">换一题</button><button class="tbtn" data-go="lesson" data-n="${pick.n}" data-anchor="f-${pick.i + 1}">去看第 ${pick.n} 课</button><button class="tbtn" data-act="close">关闭</button></div>${formulaHTML(pick.f, pick.i, pick.n)}`;
    $$('.ask', modal).forEach((d) => { d.open = false; });
    modal.classList.add('show');
  }

  /* ---------- 事件 ---------- */
  function bind() {
    $('#nav').addEventListener('click', (e) => {
      const chead = e.target.closest('.chead');
      if (chead) { const ci = +chead.dataset.chap; state.closed.has(ci) ? state.closed.delete(ci) : state.closed.add(ci); store.set(K.closed, [...state.closed]); renderNav(); return; }
      const item = e.target.closest('.litem, .res');
      if (item) { state.query = ''; $('#q').value = ''; go(+item.dataset.n, item.dataset.anchor || ''); return; }
      const home = e.target.closest('.nav-home');
      if (home) go(0);
    });
    let timer = 0;
    $('#q').addEventListener('input', (e) => { clearTimeout(timer); timer = setTimeout(() => { state.query = e.target.value; renderNav(); }, 120); });
    $('#q').addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.target.value = ''; state.query = ''; renderNav(); e.target.blur(); } });
    // 顶栏、侧栏、弹窗都在 #main 之外：监听整个文档，这些区域的 [data-act] 按钮才会生效
    document.addEventListener('click', (e) => {
      if (!(e.target instanceof Element)) return;
      const b = e.target.closest('[data-act]');
      if (b) {
        const act = b.dataset.act;
        if (act === 'wrong') { const key = b.dataset.n + '-' + b.dataset.i; state.wrong.has(key) ? state.wrong.delete(key) : state.wrong.add(key); store.set(K.wrong, [...state.wrong]); if (!state.n) { render(); const w = document.getElementById('wrong'); if (w) requestAnimationFrame(() => w.scrollIntoView({ block: 'start' })); } else { const on = state.wrong.has(key); b.classList.toggle('on', on); b.textContent = on ? '★ 已在错题本' : '☆ 加入错题本'; } return; }
        if (act === 'player') { const p = $('.player'); p.hidden = !p.hidden; b.textContent = p.hidden ? '页内播放' : '收起播放器'; return; }
        if (act === 'rand') { randomAsk(); return; }
        if (act === 'close') { $('#modal').classList.remove('show'); return; }
        if (act === 'expand') { const open = (state.openAll = !state.openAll); $$('.ask').forEach((d) => { d.open = open; }); b.textContent = open ? '收起全部答案' : '展开全部答案'; return; }
        if (act === 'theme') { const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = t; store.set(K.theme, t); b.textContent = t === 'dark' ? '☀ 浅色' : '☾ 深色'; return; }
        if (act === 'print') { window.print(); return; }
      }
      const done = e.target.closest('input[data-act="done"]');
      if (done) { done.checked ? state.done.add(state.n) : state.done.delete(state.n); store.set(K.done, [...state.done]); renderNav(); renderProgress(); return; }
      const row = e.target.closest('tr[data-n]');
      if (row) go(+row.dataset.n, row.dataset.anchor || '');
    });
    $('#modal').addEventListener('click', (e) => {
      const g = e.target.closest('[data-go]');
      if (g) { $('#modal').classList.remove('show'); go(+g.dataset.n, g.dataset.anchor || ''); return; }
      if (e.target.id === 'modal') $('#modal').classList.remove('show');
    });
    /* 目录开合只走左上角固定按钮 #menu */
    const toggleNav = () => {
      if (window.innerWidth <= 980) { document.body.classList.toggle('nav-open'); syncMenuBtn(); return; }   // 窄屏：抽屉式目录
      const closed = document.body.classList.toggle('nav-closed');                            // 宽屏：折叠左侧目录
      store.set(K.nav, closed ? 'closed' : 'open');
      syncMenuBtn();
    };
    $('#menu').addEventListener('click', toggleNav);
    $('#scrim').addEventListener('click', () => { document.body.classList.remove('nav-open'); syncMenuBtn(); });
    const sbHandle = $('#sb-resize');
    if (sbHandle) {
      let dragging = false, curW = SB_DEF;
      sbHandle.addEventListener('pointerdown', (e) => {
        if (window.innerWidth <= 980 || e.button !== 0) return;
        e.preventDefault();
        dragging = true;
        try { sbHandle.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
        document.body.classList.add('sb-resizing');
        curW = applySbw(e.clientX, false);
      });
      const moveDrag = (e) => {
        if (!dragging) return;
        curW = applySbw(e.clientX, false);
      };
      const endDrag = (e) => {
        if (!dragging) return;
        dragging = false;
        try { if (sbHandle.hasPointerCapture && sbHandle.hasPointerCapture(e.pointerId)) sbHandle.releasePointerCapture(e.pointerId); } catch (_) { /* ignore */ }
        document.body.classList.remove('sb-resizing');
        applySbw(curW, true);
      };
      window.addEventListener('pointermove', moveDrag);
      window.addEventListener('pointerup', endDrag);
      window.addEventListener('pointercancel', endDrag);
      sbHandle.addEventListener('dblclick', () => applySbw(SB_DEF, true));
      sbHandle.addEventListener('keydown', (e) => {
        if (window.innerWidth <= 980) return;
        const cur = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--sidebar-w')) || SB_DEF;
        if (e.key === 'ArrowLeft') { e.preventDefault(); e.stopPropagation(); applySbw(cur - 16, true); }
        else if (e.key === 'ArrowRight') { e.preventDefault(); e.stopPropagation(); applySbw(cur + 16, true); }
        else if (e.key === 'Home') { e.preventDefault(); e.stopPropagation(); applySbw(SB_DEF, true); }
      });
    }
    window.addEventListener('resize', () => {
      if (window.innerWidth > 980) {
        const saved = store.get(K.sbw, null);
        if (saved != null) applySbw(saved, false);
      }
    }, { passive: true });
    window.addEventListener('hashchange', render);
    window.addEventListener('scroll', () => $('#topbar').classList.toggle('scrolled', window.scrollY > 4), { passive: true });
    window.addEventListener('keydown', (e) => {
      if (/INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
      if ($('#modal').classList.contains('show')) { if (e.key === 'Escape') $('#modal').classList.remove('show'); return; }
      if (e.key === 'ArrowRight' && state.n && byN[state.n + 1]) go(state.n + 1);
      else if (e.key === 'ArrowLeft' && state.n > 1) go(state.n - 1);
      else if (e.key === '/') { e.preventDefault(); $('#q').focus(); }
      else if (e.key === 'r' || e.key === 'R') randomAsk();
    });
    let beforePrint = [];
    window.addEventListener('beforeprint', () => { beforePrint = $$('#main details').map((d) => d.open); $$('#main details').forEach((d) => { d.open = true; }); });
    window.addEventListener('afterprint', () => { $$('#main details').forEach((d, i) => { d.open = beforePrint[i]; }); });
  }

  function init() {
    buildIndex();
    bind();
    const t = store.get(K.theme, null);
    const dark = t ? t === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches;
    if (dark) document.documentElement.dataset.theme = 'dark';
    $('#theme').textContent = dark ? '☀ 浅色' : '☾ 深色';
    const sbw = store.get(K.sbw, null);
    if (sbw != null) applySbw(sbw, false);
    if (store.get(K.nav, null) === 'closed') document.body.classList.add('nav-closed');
    syncMenuBtn();
    render();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
