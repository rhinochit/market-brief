// Makes the first use of each glossary word in every [data-terms] block tappable. `TERMS` comes from the page.
// Text nodes only: headlines are untrusted, so nothing here is ever parsed as HTML.
(() => {
  const words = new Map();
  for (const [name, t] of Object.entries(TERMS)) for (const w of [name, ...t.also]) words.set(w.toLowerCase(), name);
  const escaped = [...words.keys()].sort((a, b) => b.length - a.length).map(w => w.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&'));
  const find = new RegExp(`(?<![\\p{L}\\p{N}])(?:${escaped.join('|')})(?![\\p{L}\\p{N}])`, 'giu');
  const tip = document.createElement('div'); tip.id = 'tip'; tip.popover = 'auto'; document.body.append(tip);
  let from;
  tip.addEventListener('toggle', e => {
    if (e.newState !== 'open') return;
    const word = from.getBoundingClientRect(), box = tip.getBoundingClientRect();
    const below = word.bottom + 8, fits = below + box.height < innerHeight - 70;
    tip.style.left = `${Math.max(12, Math.min(word.left, innerWidth - box.width - 12))}px`;
    tip.style.top = `${fits ? below : Math.max(12, word.top - box.height - 8)}px`;
  });
  addEventListener('scroll', () => tip.matches(':popover-open') && tip.hidePopover(), {passive: true});
  document.querySelectorAll('[data-terms]').forEach(block => {
    const used = new Set(), nodes = [];
    const walk = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) if (!walk.currentNode.parentElement.closest('a,button,summary,h1,h2,h3,h4,th,math,svg')) nodes.push(walk.currentNode);
    for (const node of nodes) {
      const text = node.data, parts = []; let at = 0;
      for (const m of text.matchAll(find)) {
        const name = words.get(m[0].toLowerCase());
        if (used.has(name)) continue;
        used.add(name);
        const b = document.createElement('button'); b.type = 'button'; b.className = 'term'; b.textContent = m[0]; b.popoverTargetElement = tip;
        b.addEventListener('click', () => {
          from = b; tip.textContent = '';
          const s = document.createElement('strong'); s.textContent = name; tip.append(s, ` ${TERMS[name].means}`);
        });
        parts.push(text.slice(at, m.index), b); at = m.index + m[0].length;
      }
      if (parts.length) node.replaceWith(...parts, text.slice(at));
    }
  });
})();
