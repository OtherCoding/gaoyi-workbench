// 左右对称布局：替换 markmap 的 _relayout（原版只会把所有分支排在右侧）。
// 根节点居中，一级模块按叶子总数切成高度相近的左右两半，其余层级各自向外延伸。
(() => {
  const Markmap = window.markmap && window.markmap.Markmap;
  if (!Markmap) throw new Error('markmap 未加载');

  const kidsOf = (n) => (n.payload && n.payload.fold ? [] : n.children || []);
  const isLeaf = (n) => kidsOf(n).length === 0;

  // 左右分侧：按各模块的叶子总数切成两半，保持原有顺序。
  // 挂在节点初始化上，这样首轮渲染时每个节点就已经知道自己在哪一侧。
  const assignSides = (root) => {
    const top = root.children || [];
    const leaves = (n) => {
      const k = n.children || [];
      return k.length ? k.reduce((s, c) => s + leaves(c), 0) : 1;
    };
    const weights = top.map(leaves);
    const total = weights.reduce((a, b) => a + b, 0);
    let best = 0;
    let bestDiff = Infinity;
    let acc = 0;
    for (let k = 0; k <= top.length; k++) {
      const diff = Math.abs(acc - (total - acc));
      if (diff < bestDiff) {
        bestDiff = diff;
        best = k;
      }
      if (k < top.length) acc += weights[k];
    }
    top.forEach((branch, i) => {
      const left = i >= best;
      branch.state.isLeft = left;
      const mark = (n) => {
        (n.children || []).forEach((c) => {
          c.state.isLeft = left;
          mark(c);
        });
      };
      mark(branch);
    });
  };
  const origInit = Markmap.prototype._initializeData;
  Markmap.prototype._initializeData = function (node) {
    const root = origInit.call(this, node);
    assignSides(root);
    return root;
  };

  Markmap.prototype._relayout = function () {
    const root = this.state.data;
    if (!root) return;
    const o = this.options;

    // 1) 量取当前可见节点的文字尺寸（与原版一致）。
    // 结构：foreignObject > 外层 div（宽度为最大宽度）> 内层 div（inline-block，实际文字）
    // 左侧节点文字右对齐：单行的把外层容器收缩到文字宽度，文字才会紧贴左侧分支；
    // 宽度取整后可能比文字窄不到 1 像素而意外折行，所以多留 1 像素并禁止折行。
    const maxWidth = o.maxWidth || 0;
    this.g.selectAll('g.markmap-node').selectAll('foreignObject').each(function (d) {
      const outer = this.firstChild;
      const inner = outer && outer.firstChild;
      if (!inner) return;
      if (!d.state.isLeft) {
        d.state.size = [inner.scrollWidth, inner.scrollHeight];
        return;
      }
      outer.style.width = '';
      inner.style.whiteSpace = '';
      const w = inner.scrollWidth;
      if (maxWidth && w < maxWidth) {
        inner.style.whiteSpace = 'nowrap';
        outer.style.width = w + 1 + 'px';
        d.state.size = [w + 1, inner.scrollHeight];
      } else {
        d.state.size = [w, inner.scrollHeight];
      }
    });

    const padX = o.paddingX;
    const gapX = o.spacingHorizontal;
    const gapY = o.spacingVertical;
    const minH = o.nodeMinHeight || 16;
    const boxOf = (n) => {
      const w = (n.state.size && n.state.size[0]) || 0;
      const h = (n.state.size && n.state.size[1]) || 0;
      return { w: w ? w + padX * 2 : 0, h: Math.max(h, minH) };
    };

    // 2) 纵向占位：每个节点的可见子树占一条竖带，节点自身在带的垂直居中处
    const bandGap = (a, b) => (isLeaf(a) && isLeaf(b) ? gapY : gapY * 2);
    const measure = (n) => {
      const kids = kidsOf(n);
      let total = 0;
      kids.forEach((k, i) => {
        if (i) total += bandGap(kids[i - 1], k);
        total += measure(k);
      });
      n.__kids = total;
      n.__band = Math.max(boxOf(n).h, total);
      return n.__band;
    };
    // anchor：靠近父节点的那条竖边（右侧节点取左边线，左侧节点取右边线）
    const place = (n, anchor, top2, isLeft, out) => {
      const { w, h } = boxOf(n);
      const y = top2 + (n.__band - h) / 2;
      const r = isLeft ? { x: anchor - w, y, width: w, height: h } : { x: anchor, y, width: w, height: h };
      n.state.rect = r;
      out.push(n);
      const kids = kidsOf(n);
      let cy = top2 + (n.__band - n.__kids) / 2;
      kids.forEach((k, i) => {
        if (i) cy += bandGap(kids[i - 1], k);
        place(k, isLeft ? r.x - gapX : r.x + w + gapX, cy, isLeft, out);
        cy += k.__band;
      });
    };

    const rootBox = boxOf(root);
    root.state.rect = { x: 0, y: 0, width: rootBox.w, height: rootBox.h };
    const placed = [];
    for (const isLeft of [false, true]) {
      const branches = (root.children || []).filter((b) => !!b.state.isLeft === isLeft);
      if (!branches.length) continue;
      let total = 0;
      branches.forEach((b, i) => {
        if (i) total += bandGap(branches[i - 1], b);
        total += measure(b);
      });
      const out = [];
      let cy = 0;
      branches.forEach((b, i) => {
        if (i) cy += bandGap(branches[i - 1], b);
        place(b, isLeft ? -gapX : rootBox.w + gapX, cy, isLeft, out);
        cy += b.__band;
      });
      // 这一侧整体垂直居中于根节点
      const shift = rootBox.h / 2 - total / 2;
      out.forEach((n) => {
        n.state.rect.y += shift;
      });
      placed.push(...out);
    }

    // 3) 整体边界（适配窗口时使用），留出圆点与边距
    let x1 = 0;
    let y1 = 0;
    let x2 = rootBox.w;
    let y2 = rootBox.h;
    placed.forEach((n) => {
      const r = n.state.rect;
      x1 = Math.min(x1, r.x);
      y1 = Math.min(y1, r.y);
      x2 = Math.max(x2, r.x + r.width);
      y2 = Math.max(y2, r.y + r.height);
    });
    this.state.rect = { x1: x1 - 10, y1: y1 - 10, x2: x2 + 16, y2: y2 + 10 };
  };
})();
