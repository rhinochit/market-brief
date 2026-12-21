// Course progress, kept in this browser only. `LESSONS` comes from the page.
(() => {
  const read = () => { try { const v = JSON.parse(localStorage.getItem('done')); return Array.isArray(v) ? v : []; } catch { return []; } };
  const button = document.getElementById('done'), line = document.getElementById('progress');
  function show() {
    const done = read().filter(s => LESSONS.some(l => l.slug === s));
    document.querySelectorAll('.lessons [data-slug]').forEach(a => a.closest('li').classList.toggle('finished', done.includes(a.dataset.slug)));
    if (button) {
      const on = done.includes(button.dataset.slug);
      button.setAttribute('aria-pressed', on); button.textContent = on ? '✓ Done' : 'Mark as done';
    }
    if (line) {
      const next = LESSONS.find(l => !done.includes(l.slug));
      line.textContent = `You have finished ${done.length} of ${LESSONS.length} lessons. `;
      const bar = document.createElement('progress'); bar.max = LESSONS.length; bar.value = done.length; bar.setAttribute('aria-hidden', 'true');
      line.append(bar);
      if (next) { const a = document.createElement('a'); a.href = `${line.dataset.base}${next.slug}.html`; a.textContent = `Continue: ${next.title}`; line.append(a); }
    }
  }
  if (button) button.onclick = () => {
    const done = read(), slug = button.dataset.slug;
    try { localStorage.setItem('done', JSON.stringify(done.includes(slug) ? done.filter(s => s !== slug) : [...done, slug])); }
    catch { button.after(' This browser is not saving progress.'); }
    show();
  };
  show(); addEventListener('pageshow', show);  // pageshow also fires when the Back button restores the page
})();
