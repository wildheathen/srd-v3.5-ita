/* Crystal Ball — indice laterale di un testo lungo (componente riusabile, nessuna dipendenza).
 *
 * Elenca i titoli di un testo, evidenzia la sezione che si sta leggendo mentre si scorre e,
 * al clic, porta al titolo. L'app lo usa nel pannello di dettaglio (Razze, Classi, Mostri, Regole…).
 *
 *   const index = createTextIndex({
 *     content,            // elemento con il testo: si indicizzano i suoi titoli
 *     scrollRoot,         // elemento che scorre (null = la pagina)
 *     mount,              // elemento che riceve l'indice (<nav class="text-index">)
 *     headings: 'h2, h3, h4',   // selettore dei titoli (facoltativo)
 *     extra: [],          // altri elementi da indicizzare, per esempio nomi in grassetto (facoltativo)
 *     minEntries: 2,      // sotto questo numero non crea niente e restituisce null
 *     offset: 76,         // spazio occupato in alto da intestazioni fisse, in px
 *     label: 'Indice',    // nome accessibile della <nav>
 *     top: 'Inizio',      // facoltativo: prima voce che riporta in cima
 *   });
 *   index.destroy();      // toglie indice e ascoltatori
 *
 * Gli id mancanti dei titoli vengono aggiunti (ti-1, ti-2…); il titolo raggiunto riceve il focus
 * (tabindex=-1) per chi usa la tastiera o un lettore di schermo.
 */
(function (global) {
  'use strict';

  let counter = 0;

  function createTextIndex(opts) {
    const o = Object.assign({ headings: 'h2, h3, h4', extra: [], minEntries: 2, offset: 76, label: 'Indice', top: '' }, opts || {});
    if (!o.content || !o.mount) return null;
    const found = [...o.content.querySelectorAll(o.headings), ...o.extra]
      .filter((h) => h.textContent.trim())
      .sort((a, b) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1));
    if (found.length < o.minEntries) return null;

    const scroller = o.scrollRoot || document.scrollingElement || document.documentElement;
    const eventTarget = o.scrollRoot || window;
    const reduce = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches
      || document.documentElement.classList.contains('reduce-motion');

    const nav = document.createElement('nav');
    nav.className = 'text-index';
    nav.setAttribute('aria-label', o.label);
    const list = document.createElement('ol');
    const links = [];

    const add = (text, target, depth) => {
      const li = document.createElement('li');
      li.className = `ti-depth-${depth}`;
      const a = document.createElement('a');
      a.href = target ? `#${target.id}` : '#';
      a.textContent = text;
      a.addEventListener('click', (e) => {
        e.preventDefault();
        const behavior = reduce() ? 'auto' : 'smooth';
        if (!target) { scroller.scrollTo({ top: 0, behavior }); return; }
        const top = target.getBoundingClientRect().top - rootTop() + scroller.scrollTop - o.offset + 4;
        scroller.scrollTo({ top, behavior });
        if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
        target.focus({ preventScroll: true });
      });
      li.appendChild(a);
      list.appendChild(li);
      links.push({ a, target });
    };

    if (o.top) add(o.top, null, 0);
    for (const h of found) {
      if (!h.id) h.id = `ti-${++counter}`;
      const depth = /^H[2-6]$/.test(h.tagName) ? Number(h.tagName[1]) - 1 : 2;
      add(h.textContent.trim().replace(/[:.]\s*$/, ''), h, depth);
    }
    nav.appendChild(list);
    o.mount.innerHTML = '';
    o.mount.appendChild(nav);

    function rootTop() {
      return o.scrollRoot ? o.scrollRoot.getBoundingClientRect().top : 0;
    }

    // Current section: the last title that has passed under the fixed header
    let current = null;
    let raf = 0;
    function update() {
      raf = 0;
      const limit = rootTop() + o.offset + 8;
      let active = o.top ? links[0] : null;
      for (const l of links) {
        if (l.target && l.target.getBoundingClientRect().top <= limit) active = l;
      }
      if (active === current) return;
      if (current) current.a.removeAttribute('aria-current');
      current = active;
      if (current) {
        current.a.setAttribute('aria-current', 'location');
        // keep the active entry visible when the index itself scrolls
        const n = nav.getBoundingClientRect();
        const r = current.a.getBoundingClientRect();
        if (r.top < n.top || r.bottom > n.bottom) nav.scrollTop += r.top - n.top - n.height / 3;
      }
    }
    const onScroll = () => { if (!raf) raf = requestAnimationFrame(update); };
    eventTarget.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    update();

    return {
      entries: links.length,
      destroy() {
        eventTarget.removeEventListener('scroll', onScroll);
        window.removeEventListener('resize', onScroll);
        if (raf) cancelAnimationFrame(raf);
        nav.remove();
      },
    };
  }

  global.createTextIndex = createTextIndex;
})(window);
