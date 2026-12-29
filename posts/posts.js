(() => {
  const journal = document.querySelector('.journal');
  const translate = (en, es, ru) => ({en, es, ru})[journal.lang];

  // Everything outside the stylesheet's reach that depends on the language.
  function label(part) {
    for (const button of part.querySelectorAll('[data-lang]')) {
      button.setAttribute('aria-pressed', String(button.dataset.lang === journal.lang));
    }
    for (const credit of part.querySelectorAll('.translation p')) {
      credit.textContent = journal.lang === 'ru' ? 'Original in Russian' : 'Machine-translated from Russian';
    }
    for (const img of part.querySelectorAll('article img')) img.alt = img.dataset[journal.lang];
  }

  // Preserve the current post even when the translations above it reflow.
  function setLanguage(language) {
    if (journal.lang === language) return;
    const entries = [...journal.querySelectorAll('article')];
    const y = innerHeight * .32;
    const reading = entries.filter(entry => entry.getBoundingClientRect().top <= y);
    const entry = reading[reading.length - 1] || entries[0];
    const rect = entry.getBoundingClientRect();
    const fraction = Math.max(0, Math.min(1, (y - rect.top) / rect.height));
    const anchor = rect.top + fraction * rect.height;
    const atStart = scrollY === 0;
    journal.lang = language;
    label(journal);
    if (!atStart) {
      const next = entry.getBoundingClientRect();
      window.scrollBy(0, next.top + fraction * next.height - anchor);
    }
  }
  const dialog = journal.querySelector('dialog');
  const series = dialog.querySelector('.series');
  const stage = dialog.querySelector('.stage');
  const back = dialog.querySelector('.back');
  const controls = dialog.querySelector('.controls');
  const counter = dialog.querySelector('[role=status]');
  const [previous, next] = controls.querySelectorAll('button');
  let frames, index, trigger;
  function view(single) {
    series.hidden = single;
    stage.hidden = !single;
    back.hidden = controls.hidden = !single || frames.length === 1;
  }
  // One frame, large.
  function show(number) {
    index = (number + frames.length) % frames.length;
    const img = frames[index].cloneNode();
    img.alt = img.dataset[journal.lang];
    img.loading = 'eager';
    stage.replaceChildren(img);
    counter.textContent = (index + 1) + ' / ' + frames.length;
    view(true);
  }
  // The whole series at once, at the frame the reader came from.
  function showSeries(number) {
    view(false);
    series.children[number].focus({preventScroll: true});
    series.children[number].scrollIntoView({block: 'center'});
  }
  // Make a year work: at the start for the whole page, then for each year that is added.
  function activate(part) {
    for (const group of part.querySelectorAll('.languages')) group.hidden = false;
    for (const button of part.querySelectorAll('[data-lang]')) button.onclick = () => setLanguage(button.dataset.lang);
    for (const link of part.querySelectorAll('.years a, .jump a')) link.onclick = jump;
    for (const album of part.querySelectorAll('[data-total]')) {
      const photos = [...album.querySelectorAll('img'), ...album.querySelector('template').content.querySelectorAll('img')];
      photos.sort((a,b) => a.dataset.frame - b.dataset.frame);
      for (const button of album.querySelectorAll('button')) {
        button.disabled = false;
        button.onclick = () => {
          trigger = button;
          frames = photos;
          dialog.querySelector('h3').textContent = album.dataset[journal.lang];
          dialog.querySelector('form button').ariaLabel = translate('Close','Cerrar','Закрыть');
          previous.ariaLabel = translate('Previous photo','Foto anterior','Предыдущее фото');
          next.ariaLabel = translate('Next photo','Foto siguiente','Следующее фото');
          back.lastElementChild.textContent = translate('All photos','Todas las fotos','Все фото');
          series.replaceChildren(...photos.map((photo, i) => {
            const frame = document.createElement('button');
            const img = photo.cloneNode();
            img.alt = img.dataset[journal.lang];
            img.loading = 'eager';
            frame.type = 'button';
            frame.className = 'frame';
            frame.style.setProperty('--r', photo.getAttribute('width') / photo.getAttribute('height'));
            frame.append(img);
            frame.onclick = () => { show(i); next.focus(); };
            return frame;
          }));
          const number = Number(button.querySelector('img')?.dataset.frame || 1) - 1;
          if (photos.length === 1) show(0);
          dialog.showModal();
          if (photos.length > 1) showSeries(number);
        };
      }
    }
  }
  activate(journal);

  back.onclick = () => showSeries(index);
  previous.onclick = () => show(index - 1);
  next.onclick = () => show(index + 1);
  dialog.onkeydown = event => {
    if (stage.hidden || frames.length === 1) return;
    if (event.key === 'ArrowRight') next.click();
    if (event.key === 'ArrowLeft') previous.click();
    if (event.key === 'Escape') {
      event.preventDefault();
      showSeries(index);
    }
  };
  let start;
  stage.ontouchstart = event => { start = event.touches.length === 1 ? event.touches[0] : null; };
  stage.ontouchend = event => {
    if (!start || frames.length === 1) return;
    const end = event.changedTouches[0];
    const dx = end.clientX - start.clientX;
    if (Math.abs(dx) > Math.max(45, Math.abs(end.clientY - start.clientY))) show(index + (dx < 0 ? 1 : -1));
    start = null;
  };
  dialog.onclose = () => {
    stage.replaceChildren();
    series.replaceChildren();
    trigger.focus({preventScroll: true});
  };

  // Older years join the page before the reader gets to its end. If one fails to load, its link stays.
  let loading;
  const load = () => loading ||= add().finally(() => { loading = null; });
  async function add() {
    const more = journal.querySelector('[data-next]');
    if (!more) return false;
    near.unobserve(more);
    more.setAttribute('aria-busy', 'true');
    try {
      const answer = await fetch(more.href);
      if (!answer.ok) throw new Error(answer.status);
      const page = new DOMParser().parseFromString(await answer.text(), 'text/html');
      const next = page.querySelector('.more');
      for (const year of page.querySelectorAll('.year')) {
        more.before(year);
        activate(year);
        label(year);
      }
      if (next) {
        more.replaceWith(next);
        near.observe(next);
      } else {
        more.remove();
      }
      return true;
    } catch {
      more.removeAttribute('aria-busy');
      return false;
    }
  }
  const near = new IntersectionObserver(([link]) => { if (link.isIntersecting) load(); }, {rootMargin: '0px 0px 1800px'});
  const more = journal.querySelector('[data-next]');
  if (more) near.observe(more);

  // A year in a list: go to it on this page, adding the years on the way. A newer one opens its own page.
  async function jump(event) {
    const link = event.currentTarget;
    const menu = link.closest('details');
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    if (link.hash === '#top') {
      event.preventDefault();
      menu.open = false;
      scrollTo({top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'});
      return;
    }
    const year = link.textContent;
    if (year > journal.querySelector('.year h2').textContent) return;
    event.preventDefault();
    const find = () => document.getElementById('year-' + year);
    while (!find()) {
      if (!await load()) {
        location.href = link.href;
        return;
      }
    }
    if (menu) menu.open = false;
    scrollTo({top: scrollY + find().closest('.year').getBoundingClientRect().top, behavior: 'instant'});
  }
  document.addEventListener('click', event => {
    for (const menu of journal.querySelectorAll('.jump[open]')) if (!menu.contains(event.target)) menu.open = false;
  });
  document.addEventListener('keydown', event => {
    const menu = event.key === 'Escape' && journal.querySelector('.jump[open]');
    if (!menu) return;
    menu.open = false;
    menu.firstElementChild.focus();
  });
})();
