/* tex.js — 极简公式排版：把公式串渲染成“按物理量着色”的 HTML。
   语法对 JSON 友好（不必写反斜杠，也兼容 TeX 命令）：
     @frac{a}{b}（或 @f{a}{b}）      分式
     @sqrt{x}                         根号
     @vec{v}                          矢量箭头
     @bar{v}                          平均值横线
     @text{...}                       正体文字
     v_0  t^2  x_{AB}  F_{合}          下标、上标
     θ μ Δ λ α β ≤ ≥ ≠ ≈ ± ⇒ → √     直接用 Unicode 字符
   同样识别：\frac \sqrt \vec \bar \text \theta \mu \Delta \cdot \times \le \ge \approx \pm
*/
(function (global) {
  'use strict';

  // 物理量 → 颜色族（颜色在 CSS 变量里定义）
  const COLOR = {
    // 数学：向量 / 小写量 红，点 / 大写字母 紫，坐标与长度 绿，虚数单位 i 蓝，夹角粉，参数棕
    a: 'c-v', b: 'c-v', c: 'c-v', d: 'c-v', p: 'c-v', q: 'c-v', u: 'c-v', v: 'c-v', w: 'c-v', e: 'c-v', o: 'c-v', z: 'c-v', f: 'c-v', g: 'c-v',
    i: 'c-a',
    x: 'c-x', y: 'c-x', n: 'c-x', m: 'c-x', r: 'c-x', s: 'c-x', h: 'c-x', l: 'c-x', R: 'c-x', S: 'c-x', V: 'c-x',
    k: 'c-k', t: 'c-k',
    theta: 'c-th', alpha: 'c-th', beta: 'c-th', phi: 'c-th', varphi: 'c-th',
    lambda: 'c-k', mu: 'c-k', pi: 'c-k',
  };
  const GREEK = {
    theta: 'θ', alpha: 'α', beta: 'β', gamma: 'γ', lambda: 'λ', mu: 'μ', pi: 'π', omega: 'ω',
    phi: 'φ', varphi: 'φ', psi: 'ψ', Delta: 'Δ', infty: '∞',
  };
  const FN = /^(sin|cos|tan|cot|sec|csc|ln|lg|log|max|min)(?![a-zA-Z])/;
  const CMD = {
    frac: 'frac', f: 'frac', dfrac: 'frac', tfrac: 'frac',
    sqrt: 'sqrt', vec: 'vec', bar: 'bar', overline: 'bar',
    text: 'text', mathrm: 'text', textrm: 'text', operatorname: 'text',
    cdot: '·', times: '×', le: '≤', leq: '≤', ge: '≥', geq: '≥', ne: '≠', neq: '≠',
    approx: '≈', pm: '±', mp: '∓', Rightarrow: '⇒', Leftrightarrow: '⇔', to: '→', propto: '∝', infty: '∞',
    quad: '\u2003', qquad: '\u2003\u2003', ',': '\u2009', ';': '\u2005', '!': '',
    sin: 'sin', cos: 'cos', tan: 'tan', cot: 'cot', ln: 'ln', log: 'log', max: 'max', min: 'min',
    left: 'left', right: 'right',
  };
  const OP_CHARS = '=+-<>±×·≤≥≠≈→⇔⇒∝~';
  const PAR_CHARS = '()[]|{}';

  function esc(t) {
    return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function colorOf(letter) {
    return COLOR[letter] || (/^[A-Z]$/.test(letter) ? 'c-F' : /^[a-z]$/.test(letter) ? 'c-v' : '');
  }

  /** 把公式串编译成 HTML。syms（可选数组）会按出现顺序收集符号的纯文本键，如 "v_0"。 */
  function compile(src, syms) {
    const s = String(src);
    let i = 0;

    function readName() {
      let j = i;
      while (j < s.length && /[a-zA-Z]/.test(s[j])) j++;
      const n = s.slice(i, j);
      i = j;
      return n;
    }
    function rawGroup() {
      if (s[i] !== '{') return s[i] === undefined ? '' : s[i++];
      let depth = 0;
      let j = i + 1;
      for (; j < s.length; j++) {
        if (s[j] === '{') depth++;
        else if (s[j] === '}') {
          if (depth === 0) break;
          depth--;
        }
      }
      const r = s.slice(i + 1, j);
      i = j + 1;
      return r;
    }
    function group() {
      if (s[i] === '{') {
        i++;
        const r = seq('}');
        if (s[i] === '}') i++;
        return r;
      }
      return atom();
    }
    // 读取 _x / ^x / _{..}：返回 {html, plain}
    function script() {
      if (s[i] === '{') {
        const raw = rawGroup();
        return { html: compile(raw), plain: raw.replace(/[{}]/g, '') };
      }
      const c = s[i];
      if (c === '@' || c === '\\') {
        const start = i;
        i++;
        const name = readName();
        const plain = GREEK[name] || CMD[name] || name;
        i = start;
        return { html: atom(), plain };
      }
      i++;
      return { html: esc(c), plain: c };
    }
    // 读取紧跟其后的 _x / ^x / _{..}（可连续多个）：返回 {sub, sup}
    function scripts(state) {
      const r = state || { sub: null, sup: null };
      while (s[i] === '_' || s[i] === '^') {
        const which = s[i++];
        const x = script();
        if (which === '_') r.sub = x;
        else r.sup = x;
      }
      return r;
    }
    function renderSymbol(ch, color, decor, sc) {
      // 矢量、平均值也收进 syms，这样 vars 里写的“v_合：合速度”才能显示
      if (syms) syms.push((decor === 'bar' ? ch + '\u0304' : ch) + (sc.sub ? '_' + sc.sub.plain : '') + (sc.sup ? '^' + sc.sup.plain : ''));
      return (
        `<span class="sym ${color}${decor ? ' ' + decor : ''}">${esc(ch)}` +
        (sc.sub ? `<sub>${sc.sub.html}</sub>` : '') +
        (sc.sup ? `<sup>${sc.sup.html}</sup>` : '') +
        '</span>'
      );
    }
    // 调用前 i 必须已越过 ch（否则会原地死循环）
    function symbolBase(ch, color, decor) {
      return renderSymbol(ch, color, decor, scripts());
    }
    function atom() {
      const c = s[i];
      if (c === undefined) return '';
      if (c === '@' || c === '\\') {
        i++;
        if (c === '\\' && s[i] === '\\') {
          i++;
          return '<br>';
        }
        const name = readName();
        const kind = CMD[name];
        if (kind === 'frac') {
          const a = group();
          const b = group();
          return `<span class="frac"><span class="num">${a}</span><span class="den">${b}</span></span>`;
        }
        if (kind === 'sqrt') {
          // @sqrt[n]{x}：方括号里是根指数（n 次方根），要显示在根号左上角
          let deg = '';
          if (s[i] === '[') {
            let j = s.indexOf(']', i + 1);
            if (j < 0) j = s.length;
            deg = compile(s.slice(i + 1, j));
            i = j + 1;
          }
          const a = group();
          return `<span class="sqrt"><span class="rad">${deg ? `<span class="deg">${deg}</span>` : ''}√</span><span class="rq">${a}</span></span>`;
        }
        if (kind === 'vec' || kind === 'bar') {
          const braced = s[i] === '{';
          if (braced) i++;
          // 单字母（后面紧跟 } 或角标）走单符号路径；@vec{AB}、@vec{OA} 这类多字母走下方的整体箭头
          if (/^[a-zA-Z]/.test(s[i]) && !FN.test(s.slice(i)) && (!braced || /^[}_^]/.test(s[i + 1] || ''))) {
            const letter = s[i++];
            const sc = scripts();                       // @vec{v_0}：括号内的角标
            if (braced && s[i] === '}') i++;
            scripts(sc);                                 // @vec{v}_{合}、@vec{v}^2：括号外的角标
            return renderSymbol(letter, colorOf(letter), kind, sc);
          }
          if (braced) {
            const word = (s.slice(i).match(/^[A-Za-z]+/) || [''])[0];
            if (syms && word) syms.push(word);             // @vec{AB}：整体进图例，vars 里写 AB 的含义
            const inner = seq('}');
            if (s[i] === '}') i++;
            const sc = scripts();                           // @vec{AB}^2、@vec{AB}_1：括号外的角标
            return `<span class="${kind}-wrap">${inner}</span>` + (sc.sub ? `<sub>${sc.sub.html}</sub>` : '') + (sc.sup ? `<sup>${sc.sup.html}</sup>` : '');
          }
          const inner = atom();
          return `<span class="${kind}-wrap">${inner}</span>`;
        }
        if (kind === 'text') return `<span class="txt">${esc(rawGroup())}</span>`;
        if (kind === 'left' || kind === 'right') {
          let d = s[i];
          if (d === '\\') {
            i++;
            d = readName() === '{' ? '{' : '}';
          } else if (d !== undefined) i++;
          return `<span class="par">${esc(d)}</span>`;
        }
        if (name === 'Delta') {
          // Δx / Δv / Δt：与后面的物理量同色，并合并为一个符号
          let ch = 'Δ';
          let color = '';
          if (/^[a-zA-Z]/.test(s[i]) && !FN.test(s.slice(i))) {
            const letter = s[i++];
            ch += letter;
            color = colorOf(letter);
          }
          return symbolBase(ch, color);
        }
        if (GREEK[name]) {
          const plain = GREEK[name];
          const color = COLOR[name] || '';
          // θ、μ 等按希腊字母本身着色
          return symbolBase(plain, color);
        }
        if (kind) {
          if (!/[a-z]{2,}/.test(kind)) return `<span class="op">${esc(kind)}</span>`;
          // @sin^2 α、@log_a N：函数名后面直接跟的角标并入函数名，不再把 ^ 和 _ 当普通字符显示
          let sub = '';
          let sup = '';
          while (s[i] === '_' || s[i] === '^') {
            const which = s[i++];
            const r = compile(rawGroup());
            if (which === '_') sub = r; else sup = r;
          }
          return `<span class="fn">${kind}${sub ? `<sub>${sub}</sub>` : ''}${sup ? `<sup>${sup}</sup>` : ''}</span>`;
        }
        return `<span class="txt">${esc(name)}</span>`;
      }
      if (/[0-9]/.test(c)) {
        let j = i;
        while (j < s.length && /[0-9.]/.test(s[j])) j++;
        const n = s.slice(i, j);
        i = j;
        // 数字后跟 ^2 / _1：如 5^2、3^2，要排成上标而不是普通字符
        if (s[i] === '^' || s[i] === '_') {
          const sc = scripts();
          return `<span class="num">${n}${sc.sub ? `<sub>${sc.sub.html}</sub>` : ''}${sc.sup ? `<sup>${sc.sup.html}</sup>` : ''}</span>`;
        }
        return `<span class="num">${n}</span>`;
      }
      if (/[a-zA-Z]/.test(c)) {
        const m = FN.exec(s.slice(i));
        if (m) {
          i += m[1].length;
          // 函数名可以带角标：log_a N（底数）、sin^2 α（平方）；此前 ^ 和 _ 会原样显示
          let sub = '';
          let sup = '';
          while (s[i] === '_' || s[i] === '^') {
            const which = s[i++];
            const r = compile(rawGroup());
            if (which === '_') sub = r; else sup = r;
          }
          return `<span class="fn">${m[1]}${sub ? `<sub>${sub}</sub>` : ''}${sup ? `<sup>${sup}</sup>` : ''}</span>`;
        }
        i++;                                             // 先越过字母，再读角标
        return symbolBase(c, colorOf(c));
      }
      // 直接写的希腊字母与 Δ：按物理量着色；Δv / Δt 合并为一个符号
      const gk = Object.keys(GREEK).find((k) => k !== 'Delta' && GREEK[k] === c);
      if (gk) {
        i++;
        return symbolBase(c, COLOR[gk] || '');
      }
      if (c === 'Δ') {
        let ch = 'Δ';
        let color = '';
        i++;                                             // 先越过 Δ 本身
        if (/^[a-zA-Z]/.test(s[i]) && !FN.test(s.slice(i))) {
          const letter = s[i++];
          ch += letter;
          color = colorOf(letter);
        }
        return symbolBase(ch, color);
      }
      if (c === ' ' || c === '~') {
        i++;
        return '\u2009';
      }
      if (c === '∁') {                                   // 补集符号 ∁_U A：U 作为下标
        i++;
        const sc = scripts();
        return `<span class="sym">${esc(c)}${sc.sub ? `<sub>${sc.sub.html}</sub>` : ''}${sc.sup ? `<sup>${sc.sup.html}</sup>` : ''}</span>`;
      }
      if (c === '(') {
        // 括号整体可带角标：(v_0 sin θ)^2 → (v₀ sin θ)²；嵌套括号由 atom 递归处理
        i++;
        const inner = seq(')');
        if (s[i] === ')') i++;
        const sc = scripts();
        return `<span class="par">(</span>${inner}<span class="par">)</span>` + (sc.sub ? `<sub>${sc.sub.html}</sub>` : '') + (sc.sup ? `<sup>${sc.sup.html}</sup>` : '');
      }
      if (PAR_CHARS.includes(c)) {
        i++;
        return `<span class="par">${esc(c)}</span>`;
      }
      i++;
      if (OP_CHARS.includes(c)) return `<span class="op">${esc(c)}</span>`;
      return `<span class="txt">${esc(c)}</span>`;
    }
    function seq(stop) {
      let out = '';
      while (i < s.length && s[i] !== stop) out += atom();
      return out;
    }
    return seq();
  }

  /** 行内公式：$...$ 里的内容。返回 HTML。 */
  function inline(text) {
    return String(text)
      .replace(/\$([^$]+)\$/g, (_, m) => `<span class="im">${compile(m)}</span>`)
      .replace(/`([^`]+)`/g, '<code>$1</code>');
  }

  /** 把公式串转成纯文本（用于搜索、alt、校验）。 */
  function plain(src) {
    return String(src)
      .replace(/@(frac|f)\{([^{}]*)\}\{([^{}]*)\}/g, '($2)/($3)')
      .replace(/@(sqrt)(?:\[([^\]]*)\])?\{([^{}]*)\}/g, (_, k, d, b) => (d ? d + '√' : '√') + '(' + b + ')')
      .replace(/\\(frac|dfrac|tfrac)\{([^{}]*)\}\{([^{}]*)\}/g, '($2)/($3)')
      .replace(/@(?=(?:sin|cos|tan|cot|sec|csc|ln|lg|log|max|min)\b)/g, '')   // @sin^2 α → sin^2 α（搜索索引用）
      .replace(/@(vec|bar|text)\{|\\(vec|bar|text|mathrm)\{/g, '{')
      .replace(/[{}]/g, '')
      .trim();
  }

  global.Tex = { compile, inline, plain, COLOR, GREEK };
})(typeof window !== 'undefined' ? window : globalThis);
