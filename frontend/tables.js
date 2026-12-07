/* Crystal Ball — tabelle dei testi (componente riusabile, nessuna dipendenza).
 *
 * I dati hanno tabelle molto diverse: con o senza <th>, con testate doppie, note in fondo, colspan sbagliati.
 * Qui si riconoscono le parti e si aggiungono classi e una cornice che scorre di lato; parole e dati non cambiano.
 * Lo stile è in style.css (sezione «Tabelle»).
 *
 *   decorateTables(root, { label: 'Tabella', yes: 'Sì', no: 'No' });
 *
 * Risultato:  figure.tbl > figcaption? + .tbl-box > .tbl-scroll > table
 *   tr.tbl-sub   titolo di gruppo in mezzo alla tabella
 *   tr.tbl-note  nota in fondo
 *   .c-num       numeri a destra         .c-tok   valori corti al centro
 *   .c-seq       dadi e serie (+6/+1) a sinistra, senza andare a capo
 */
(function (global) {
  'use strict';

  const DASH = /^(?:[-–—−]+|[?])$/;  // "?" is a dash lost in some data
  const NUM = /^[+\-–−±×x]?\d[\d.,]*(?:\s?(?:gp|sp|cp|pp|xp|mo|ma|mr|mp|lbs?\.?|ft\.?|kg|m|%))?\*?$/i;
  const TOK = /^\(?[+\-–−×x]?\d[\d+\-–−/.,]*(?:st|nd|rd|th|°|ª|%)?\+?\)?\*?$/i;
  const SEQ = /^[+\-–−]\d+(?:\/[+\-–−]\d+)+$/;
  const DICE = /^\d*d\d+/i;

  // Kind of a column from its values: 'num' (right), 'tok' (centred), 'seq' (left, one line) or 'text'
  function columnKind(values) {
    const all = values.map((v) => String(v || '').replace(/\s+/g, ' ').trim());
    const v = all.filter((x) => x && !DASH.test(x));
    if (!v.length) return all.some(Boolean) ? 'tok' : 'text';
    const most = (test) => v.filter(test).length >= v.length * 0.8;
    if (most((x) => DICE.test(x) && x.length <= 16)) return 'seq';
    if (v.some((x) => SEQ.test(x)) && most((x) => TOK.test(x))) return 'seq';
    if (most((x) => NUM.test(x))) {
      // same length and no sign: centred, the digits are aligned anyway
      return v.every((x) => x.length === v[0].length && /^\d+$/.test(x)) ? 'tok' : 'num';
    }
    return most((x) => TOK.test(x)) ? 'tok' : 'text';
  }

  const textOf = (el) => el.textContent.replace(/\s+/g, ' ').trim();

  // Text of a cell without the footnote marks
  function valueOf(cell) {
    if (cell.querySelector('.tbl-yn')) return '1';  // yes/no mark: a short value
    if (!cell.querySelector('sup')) return textOf(cell);
    const c = cell.cloneNode(true);
    c.querySelectorAll('sup').forEach((s) => s.remove());
    return textOf(c);
  }

  const rowWidth = (row) => [...row.cells].reduce((n, c) => n + c.colSpan, 0);
  const filled = (row) => [...row.cells].filter((c) => textOf(c) || c.querySelector('img, svg'));

  function allTh(row) {
    const f = filled(row);
    return f.length > 0 && f.every((c) => c.tagName === 'TH');
  }

  // First row of a table without <th>: every cell in bold…
  function allBold(row) {
    const f = filled(row);
    return f.length > 1 && f.every((c) => {
      const bold = [...c.querySelectorAll('b, strong')].map(textOf).join('');
      return bold.replace(/\s/g, '') === textOf(c).replace(/\s/g, '');
    });
  }

  // …or words only, above at least one column of values
  function wordsAboveValues(rows) {
    const first = [...rows[0].cells];
    if (rows.length < 3 || first.length < 2 || filled(rows[0]).length !== first.length) return false;
    if (first.some((c) => c.colSpan > 1 || /\d/.test(textOf(c)))) return false;
    const body = rows.slice(1).filter((r) => r.cells.length === first.length);
    return body.length > 1 && first.some((_, i) => columnKind(body.map((r) => valueOf(r.cells[i]))) !== 'text');
  }

  function toTh(cell) {
    if (cell.tagName === 'TH' || !textOf(cell)) return cell;
    const th = document.createElement('th');
    [...cell.attributes].forEach((a) => th.setAttribute(a.name, a.value));
    th.append(...cell.childNodes);
    cell.replaceWith(th);
    return th;
  }

  // Column of every cell, counting colspan and rowspan
  function eachCell(rows, fn) {
    const busy = [];
    for (const row of rows) {
      let col = 0;
      for (const cell of [...row.cells]) {
        while (busy[col] > 0) col++;
        fn(cell, col, row);
        for (let i = 0; i < cell.colSpan; i++) busy[col + i] = cell.rowSpan;
        col += cell.colSpan;
      }
      for (let i = 0; i < busy.length; i++) if (busy[i] > 0) busy[i]--;
    }
  }

  function yesNoMarks(root, o) {
    root.querySelectorAll('img.yes-no-icon').forEach((img) => {
      const yes = /^yes$/i.test(img.alt);
      const mark = document.createElement('span');
      mark.className = `tbl-yn ${yes ? 'yes' : 'no'}`;
      mark.innerHTML = `<svg class="icon" aria-hidden="true"><use href="#${yes ? 'i-check' : 'i-x'}"/></svg><span class="sr-only"></span>`;
      mark.querySelector('.sr-only').textContent = yes ? o.yes : o.no;
      img.replaceWith(mark);
    });
  }

  let counter = 0;

  function decorate(table, o) {
    const rows = [...table.rows];
    const cols = Math.max(0, ...rows.map(rowWidth));
    // a table used only to lay out text
    if (!rows.length || table.querySelector('table') || (cols < 2 && !table.querySelector('th'))) {
      table.classList.add('tbl-layout');
      return;
    }

    // Header rows: the leading ones made of <th>; without <th>, the first one if it reads like a header
    let head = 0;
    while (head < rows.length - 1 && allTh(rows[head])) head++;
    if (!head && rows.length > 1 && !table.querySelector('th') && (allBold(rows[0]) || wordsAboveValues(rows))) head = 1;

    // A colspan wider than the table adds empty columns: cut it
    const body = rows.slice(head);
    const full = (r) => r.cells.length === 1 && r.cells[0].colSpan > 1;
    const width = Math.max(0, ...body.filter((r) => !full(r)).map(rowWidth)) || cols;
    for (const row of rows) {
      let extra = rowWidth(row) - width;
      for (const c of [...row.cells].reverse()) {
        if (extra <= 0) break;
        const cut = Math.min(extra, c.colSpan - 1);
        c.colSpan -= cut;
        extra -= cut;
      }
    }

    if (head) {
      const thead = table.tHead || table.createTHead();
      rows.slice(0, head).forEach((r, i) => {
        thead.appendChild(r);
        [...r.cells].forEach((c) => {
          const th = toTh(c);
          if (th.tagName === 'TH') th.scope = th.colSpan > 1 ? 'colgroup' : 'col';
          if (th.colSpan > 1 && textOf(th)) th.classList.add(th.colSpan >= width ? 'tbl-title' : 'tbl-group');
        });
        // the first column stays in view while scrolling: its empty header must be one column wide
        const first = r.cells[0];
        if (first && first.colSpan > 1 && !textOf(first)) {
          const rest = first.cloneNode(false);
          rest.colSpan = first.colSpan - 1;
          first.colSpan = 1;
          first.after(rest);
        }
        if (i === head - 1) r.classList.add('tbl-last');
      });
    }

    // Notes at the bottom, titles in the middle
    const spans = (r) => r.cells.length === 1 && (r.cells[0].colSpan >= width && width > 1);
    let end = body.length;
    while (end > 0 && spans(body[end - 1])) body[--end].classList.add('tbl-note');
    body.slice(0, end).forEach((r) => { if (spans(r) || allTh(r)) r.classList.add('tbl-sub'); });

    // Notes and titles stay as wide as what is visible, so on the phone they are not cut
    body.filter((r) => r.matches('.tbl-note, .tbl-sub') && spans(r)).forEach((r) => {
      const line = document.createElement('span');
      line.className = 'tbl-line';
      line.append(...r.cells[0].childNodes);
      r.cells[0].appendChild(line);
    });

    // Stripes: count only the plain rows, and start again after a title
    let n = 0;
    body.forEach((r) => {
      if (r.classList.contains('tbl-sub')) { n = 0; return; }
      if (!r.classList.contains('tbl-note') && n++ % 2) r.classList.add('tbl-alt');
    });

    // Alignment by column
    const plain = body.filter((r) => !r.classList.contains('tbl-note') && !r.classList.contains('tbl-sub'));
    const values = [];
    eachCell(plain, (c, col) => { if (c.colSpan === 1) (values[col] = values[col] || []).push(valueOf(c)); });
    const kinds = Array.from({ length: width }, (_, i) => {
      const k = columnKind(values[i] || []);
      return i === 0 && k === 'tok' ? 'seq' : k;  // the first column starts at the edge
    });
    if (head) {
      const byName = {};
      eachCell([...table.tHead.rows].slice(-1), (c, col) => { if (textOf(c)) (byName[textOf(c)] = byName[textOf(c)] || []).push(col); });
      Object.values(byName).filter((l) => l.length > 1).forEach((l) => {
        const k = ['text', 'seq', 'num', 'tok'].find((x) => l.some((col) => kinds[col] === x));
        l.forEach((col) => { kinds[col] = k; });
      });
    }
    const mark = (c, col) => {
      if (c.colSpan > 1 || !kinds[col] || kinds[col] === 'text') return;
      c.classList.add(`c-${kinds[col]}`);
    };
    eachCell(plain, mark);
    if (head) eachCell([...table.tHead.rows], mark);
    plain.forEach((r) => { if (r.cells[0] && r.cells[0].tagName === 'TH') r.cells[0].scope = 'row'; });

    // Frame
    const fig = document.createElement('figure');
    fig.className = 'tbl';
    if (width >= 6) fig.classList.add('tbl--wide');
    if (width >= 4) fig.classList.add('tbl--pin');
    if (kinds.includes('text')) fig.classList.add('tbl--words');
    const caption = table.caption;
    table.replaceWith(fig);
    if (caption) {
      const fc = document.createElement('figcaption');
      fc.id = `tbl-${++counter}`;
      fc.append(...caption.childNodes);
      caption.remove();
      if (textOf(fc)) { fig.appendChild(fc); table.setAttribute('aria-labelledby', fc.id); }
    }
    const box = document.createElement('div');
    box.className = 'tbl-box';
    const scroll = document.createElement('div');
    scroll.className = 'tbl-scroll';
    scroll.appendChild(table);
    box.appendChild(scroll);
    fig.appendChild(box);

    // Only a table that really scrolls is a keyboard stop, with a shade on the side that hides something
    const update = () => {
      const over = scroll.scrollWidth - scroll.clientWidth;
      const scrolls = over > 1;
      scroll.style.setProperty('--tbl-view', `${scroll.clientWidth}px`);
      box.classList.toggle('more-l', scrolls && scroll.scrollLeft > 1);
      box.classList.toggle('more-r', scrolls && scroll.scrollLeft < over - 1);
      if (scrolls) {
        scroll.tabIndex = 0;
        scroll.setAttribute('role', 'region');
        if (table.hasAttribute('aria-labelledby')) scroll.setAttribute('aria-labelledby', table.getAttribute('aria-labelledby'));
        else scroll.setAttribute('aria-label', o.label);
      } else {
        ['tabindex', 'role', 'aria-label', 'aria-labelledby'].forEach((a) => scroll.removeAttribute(a));
      }
    };
    scroll.addEventListener('scroll', update, { passive: true });
    if (typeof ResizeObserver === 'function') new ResizeObserver(update).observe(scroll);
    update();
  }

  function decorateTables(root, opts) {
    if (!root) return;
    const o = Object.assign({ label: 'Tabella', yes: 'Sì', no: 'No' }, opts || {});
    yesNoMarks(root, o);
    // inner tables first, so the outer one is left as plain layout
    [...root.querySelectorAll('.desc-html table')].reverse().forEach((t) => decorate(t, o));
  }

  global.decorateTables = decorateTables;
  if (typeof module !== 'undefined' && module.exports) module.exports = { columnKind };
})(typeof window !== 'undefined' ? window : globalThis);
