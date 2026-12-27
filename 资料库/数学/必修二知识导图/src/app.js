// 顶栏：图例、按层级展开、搜索、章节跳转；节点里的链接在新标签页打开对应讲义。
// 支持 URL 参数直达某个视图：#level=4  #q=数量积  #jump=2  #selftest=1
(() => {
  const mm = window.mm;
  const d3 = window.d3;
  if (!mm || !d3) return;

  const walk = (fn) => {
    const rec = (n) => {
      fn(n);
      (n.children || []).forEach(rec);
    };
    rec(mm.state.data);
  };
  const textCache = new Map();
  const textOf = (n) => {
    if (!textCache.has(n)) {
      const div = document.createElement('div');
      div.innerHTML = n.content || '';
      textCache.set(n, div.textContent || '');
    }
    return textCache.get(n);
  };
  const setFold = (n, fold) => {
    n.payload = Object.assign({}, n.payload, { fold });
  };
  const hasKids = (n) => (n.children || []).length > 0;
  // 根节点永远保持展开，否则整张图只剩中心一个点
  const foldAllButRoot = () => {
    walk((n) => {
      if (hasKids(n) && n !== mm.state.data) setFold(n, 1);
    });
  };
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  let total = 0;
  walk(() => {
    total += 1;
  });
  let modules = mm.state.data.children || [];
  const chapters = modules.filter((b) => /^第\d+章/.test(textOf(b))).length;

  // ---- 节点里的链接：数学讲义、物理讲义都在新标签页打开，导图本身保持原状 ----
  // 库只给圆点挂了点击事件，文字里的链接用捕获阶段接管，先于缩放等手势处理。
  // href 在 DOM 里是百分号编码的（「物理」变成 %E7%89%A9…），CSS 选择器认不出来，
  // 所以每次重绘后按解码结果给物理讲义的链接打上 mm-physics 类，用来显示物理青。
  const tagLinks = () => {
    mm.svg.node().querySelectorAll('g.markmap-node a[href]').forEach((a) => {
      let isPhysics = false;
      try {
        isPhysics = decodeURI(a.getAttribute('href') || '').includes('/物理/');
      } catch (err) {
        isPhysics = false;
      }
      a.classList.toggle('mm-physics', isPhysics);
    });
  };
  tagLinks();
  if (window.MutationObserver && mm.g) {
    new MutationObserver(tagLinks).observe(mm.g.node(), { childList: true, subtree: true });
  }
  mm.svg.node().addEventListener(
    'click',
    (e) => {
      const a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
      if (!a) return;
      e.preventDefault();
      e.stopPropagation();
      window.open(a.getAttribute('href'), '_blank', 'noopener');
    },
    true
  );

  // ---- 顶栏 ----
  const bar = document.createElement('header');
  bar.id = 'mm-bar';
  bar.innerHTML = [
    '<a id="mm-home" href="../../../index.html" aria-label="返回工作台">← 工作台</a>',
    '<div class="brand"><b>必修二 · 数学 × 物理</b><span>知识导图 · 苏教版数学必修第二册 × 物理必修第二册 · ' + chapters + ' 章 ' + total + ' 个节点</span></div>',
    '<div class="group"><span class="label">展开到</span>',
    '<span id="mm-levels">',
    '<button data-level="2" title="只看九个分支">总览</button>',
    '<button data-level="3" class="active" title="显示每章下的节">章</button>',
    '<button data-level="4" title="显示到知识点">知识点</button>',
    '<button data-level="99" title="展开全部">全部</button>',
    '</span>',
    '<button id="mm-star" title="只显示带 ★ 或 ▲ 的节点及其所在章节，考前复习用">只看 ★</button>',
    '</div>',
    '<div class="group"><span class="label">跳转到章</span><select id="mm-jump"><option value="">选择章…</option></select></div>',
    '<div class="group"><input id="mm-q" type="search" placeholder="搜索知识点，如：数量积" /><span id="mm-count"></span></div>',
    '<div class="legend"><span>★ 高频核心</span><span>▲ 难点</span><span>○ 了解拓展</span></div>',
    '<div id="mm-hint">点击圆点展开或折叠 · 「只看 ★」切换考前视图 · 蓝色链接打开数学讲义，青色链接打开物理讲义（新标签页） · 拖动或双指滚动可平移 · 捏合或按住 Ctrl 滚动可缩放</div>'
  ].join('');
  document.body.insertBefore(bar, document.body.firstChild);

  // 库自带的工具栏（缩放、适配窗口、递归折叠、深色）默认悬浮在右下角，会挡住导图，挪进顶栏
  setTimeout(() => {
    const toolbar = document.querySelector('.mm-toolbar');
    if (toolbar) {
      toolbar.removeAttribute('style');
      bar.appendChild(toolbar);
    }
  }, 100);

  // ---- 工具 ----
  // 把一组节点的范围缩放到铺满窗口。
  // 整图放不下时不一味缩小（文字会看不清）：至少保证横向放得下，不用左右平移，
  // 缩放比例尽量不低于 READABLE，纵向超出部分靠平移查看。
  // exact 为真时不做这个保底，严格整图放进窗口（初次加载用）。
  const READABLE = 0.8;
  const fitTo = (rects, exact) => {
    if (!rects.length) return Promise.resolve();
    const el = mm.svg.node();
    const W = el.clientWidth;
    const H = el.clientHeight;
    let x1 = Infinity;
    let y1 = Infinity;
    let x2 = -Infinity;
    let y2 = -Infinity;
    rects.forEach((r) => {
      x1 = Math.min(x1, r.x);
      y1 = Math.min(y1, r.y);
      x2 = Math.max(x2, r.x + r.width);
      y2 = Math.max(y2, r.y + r.height);
    });
    const kFit = Math.min(W / (x2 - x1), H / (y2 - y1), mm.options.maxInitialScale || 2) * 0.95;
    const k = exact ? kFit : Math.max(kFit, Math.min(READABLE, (W / (x2 - x1)) * 0.95));
    // 放得下时居中；纵向放不下时顶对齐——从分支的第一行开始看，往下平移看余下的
    const w = (x2 - x1) * k;
    const h = (y2 - y1) * k;
    const t = d3.zoomIdentity
      .translate((w <= W ? (W - w) / 2 : 0) - x1 * k, (h <= H ? (H - h) / 2 : 16) - y1 * k)
      .scale(k);
    return mm.svg.transition('mm-fit').duration(300).call(mm.zoom.transform, t).end().catch(() => {});
  };
  const fitWholeMap = (exact) => {
    const b = mm.state.rect;
    return fitTo([{ x: b.x1, y: b.y1, width: b.x2 - b.x1, height: b.y2 - b.y1 }], exact);
  };

  // 跳转时只显示选中的分支：其余分支和连线暂时隐藏（它们只是折叠，位置还在，连线会留在画面上）。
  // 展开层级、重新搜索、再次跳转之前先全部恢复。
  const showAll = () => {
    mm.g.selectAll('g.markmap-node, path.markmap-link').style('display', '');
  };
  const isolate = (branch) => {
    const keep = new Set([mm.state.data]);
    const rec = (n) => {
      keep.add(n);
      (n.children || []).forEach(rec);
    };
    rec(branch);
    mm.g.selectAll('g.markmap-node').filter((d) => !keep.has(d)).style('display', 'none');
    mm.g.selectAll('path.markmap-link').filter((d) => !keep.has(d.target)).style('display', 'none');
  };

  // ---- 按层级展开 ----
  const levelBtns = Array.from(bar.querySelectorAll('#mm-levels button'));
  const clearActive = () => levelBtns.forEach((b) => b.classList.remove('active'));
  const expandTo = async (level) => {
    await leaveStarMode();
    showAll();
    walk((n) => {
      if (hasKids(n)) setFold(n, n.state.depth >= level ? 1 : 0);
    });
    await mm.renderData();
    await fitWholeMap();
  };
  levelBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      clearActive();
      btn.classList.add('active');
      expandTo(Number(btn.dataset.level));
    });
  });

  // ---- 考前模式：只看 ★ / ▲ ----
  // 用一棵修剪过的树整体替换数据：只保留带标记的节点和它们所在的章节。
  // 保留了下级的节点默认展开，其余只留标题——标题本身就是合书默写的提纲。
  const fullRoot = mm.state.data;
  let starMode = false;
  const hasMark = (n) => /[★▲]/.test(textOf(n));
  const prune = (n) => {
    const kids = (n.children || []).map(prune).filter(Boolean);
    if (!kids.length && n !== fullRoot && !hasMark(n)) return null;
    return { content: n.content, state: n.state, payload: { fold: kids.length ? 0 : 1 }, children: kids };
  };
  const starBtn = bar.querySelector('#mm-star');
  const enterStarMode = async () => {
    clearActive();
    starBtn.classList.add('active');
    starMode = true;
    await mm.setData(prune(fullRoot));
    await fitWholeMap(true);
  };
  const leaveStarMode = async () => {
    if (!starMode) return;
    starMode = false;
    starBtn.classList.remove('active');
    await mm.setData(fullRoot);
    // setData 会重新克隆一级分支，跳转用的分支引用要跟着换
    modules = mm.state.data.children || [];
  };
  starBtn.addEventListener('click', () => {
    if (starMode) {
      leaveStarMode()
        .then(() => expandTo(3))
        .then(() => {
          clearActive();
          levelBtns[1].classList.add('active');
        });
    } else {
      enterStarMode();
    }
  });

  // ---- 章节跳转 ----
  const jump = bar.querySelector('#mm-jump');
  modules.forEach((b, i) => {
    const opt = document.createElement('option');
    opt.value = String(i);
    opt.textContent = textOf(b);
    jump.append(opt);
  });
  const jumpTo = async (idx) => {
    // 先退出考前模式再取分支：setData 恢复后分支对象是新的克隆
    await leaveStarMode();
    const branch = modules[idx];
    if (!branch) return;
    showAll();
    clearActive();
    foldAllButRoot();
    const open = (n) => {
      if (!hasKids(n)) return;
      setFold(n, 0);
      n.children.forEach(open);
    };
    open(branch);
    await mm.renderData();
    isolate(branch);
    const rects = [];
    const collect = (n) => {
      rects.push(n.state.rect);
      (n.children || []).forEach(collect);
    };
    collect(branch);
    await fitTo(rects);
  };
  jump.addEventListener('change', () => {
    const v = jump.value;
    jump.value = '';
    if (v !== '') jumpTo(Number(v));
  });

  // ---- 搜索 ----
  const input = bar.querySelector('#mm-q');
  const countEl = bar.querySelector('#mm-count');
  let timer = null;
  // 命中标记写在节点数据里，库每次重绘都会据此生成样式类
  let hitNodes = [];
  const clearHits = () => {
    hitNodes.forEach((n) => {
      n.state.hit = false;
    });
    hitNodes = [];
  };
  const runSearch = async (kw) => {
    await leaveStarMode();
    showAll();
    clearHits();
    const word = (kw !== undefined ? kw : input.value).trim().toLowerCase();
    if (!word) {
      countEl.textContent = '';
      await mm.renderData();
      return;
    }
    const parents = new Map();
    walk((n) => (n.children || []).forEach((c) => parents.set(c, n)));
    hitNodes = [];
    walk((n) => {
      if (textOf(n).toLowerCase().includes(word)) hitNodes.push(n);
    });
    hitNodes.forEach((n) => {
      n.state.hit = true;
    });
    foldAllButRoot();
    // 命中节点的祖先全部展开，命中节点自身保持折叠，视图更紧凑
    const openSet = new Set();
    hitNodes.forEach((h) => {
      let p = parents.get(h);
      while (p) {
        openSet.add(p);
        p = parents.get(p);
      }
    });
    openSet.forEach((p) => setFold(p, 0));
    clearActive();
    await mm.renderData();
    countEl.textContent = hitNodes.length ? hitNodes.length + ' 个结果' : '无结果';
    if (hitNodes.length) await fitTo(hitNodes.map((h) => h.state.rect));
  };
  input.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(runSearch, 250);
  });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      clearTimeout(timer);
      runSearch();
    } else if (e.key === 'Escape') {
      clearTimeout(timer);
      input.value = '';
      runSearch();
    }
  });

  // ---- 自检：可见节点数、是否有节点重叠（供自动化核对） ----
  window.__mmReport = () => {
    const nodes = [];
    mm.g.selectAll('g.markmap-node').each(function (d) {
      if (this.style.display !== 'none') nodes.push(d);
    });
    const overlaps = [];
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i].state.rect;
        const b = nodes[j].state.rect;
        const w = Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x);
        const h = Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y);
        if (w > 0.5 && h > 0.5) overlaps.push(textOf(nodes[i]) + ' ⟷ ' + textOf(nodes[j]));
      }
    }
    const side = { left: 0, right: 0 };
    nodes.forEach((n) => {
      side[n.state.isLeft ? 'left' : 'right'] += 1;
    });
    const fo = document.querySelector('g.markmap-node foreignObject');
    const links = Array.from(document.querySelectorAll('g.markmap-node a[href]'));
    return {
      visible: nodes.length,
      overlaps: overlaps.length,
      examples: overlaps.slice(0, 5),
      side,
      bounds: mm.state.rect,
      hit: nodes.filter((n) => n.state.hit).length,
      hitDom: document.querySelectorAll('g.markmap-hit').length,
      star: starMode,
      links: links.length,
      linkHrefs: links.slice(0, 4).map((a) => a.getAttribute('href')),
      opacity: fo ? Number(getComputedStyle(fo).opacity).toFixed(2) : null
    };
  };

  // ---- URL 参数直达 ----
  const params = new URLSearchParams(location.hash.replace(/^#/, ''));
  setTimeout(async () => {
    const lv = params.get('level');
    // 库自带的初始适配把根节点顶端放在画布中心、几乎不留边距，左右布局会被顶出窗口下沿；
    // 没有指定视图时按真实边界重新适配一次
    if (!lv && !params.get('jump') && !params.get('q')) {
      await sleep(400);
      await fitWholeMap(true);
    }
    if (params.get('star')) {
      await sleep(300);
      await enterStarMode();
    }
    if (lv) {
      const b = levelBtns.find((x) => x.dataset.level === lv);
      if (b) b.click();
    }
    if (params.get('jump')) {
      await jumpTo(Number(params.get('jump')));
    }
    if (params.get('q')) {
      input.value = params.get('q');
      await runSearch();
    }
    if (params.get('selftest')) {
      await sleep(1200);
      const pre = document.createElement('pre');
      pre.id = 'mm-selftest';
      pre.textContent = 'SELFTEST ' + JSON.stringify(window.__mmReport());
      document.body.append(pre);
    }
  }, 500);
})();
