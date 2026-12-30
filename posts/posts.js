(() => {
  const journal = document.querySelector('.journal');

  // A reader who came from a homepage without a blog of its own, such as /ar/ or /es-MX/, goes back there.
  try {
    const [lang, home] = (sessionStorage.home || '').split(' ');
    if (home && document.documentElement.lang === lang) {
      for (const link of document.querySelectorAll('.site-header a')) {
        if (!link.hreflang && !link.pathname.includes('/posts/')) link.href = home + link.hash;
      }
    }
    document.addEventListener('click', event => { if (event.target.closest('a[hreflang]')) delete sessionStorage.home; }, true);
  } catch {}

  // Another language opens at the post being read, on the page of its year.
  document.addEventListener('click', event => {
    const link = event.target.closest('a[hreflang]');
    if (!link || scrollY < 200) return;
    const read = [...journal.querySelectorAll('article')].find(entry => entry.getBoundingClientRect().bottom > 140);
    if (!read) return;
    const year = read.closest('.year')?.querySelector('h2').textContent;
    if (!year) return;   // the page of one post: its menu already leads to the post
    link.href = link.pathname.replace(/posts\/.*/, 'posts/') + (journal.dataset.front.includes(year) ? '' : year + '/') + '#' + read.id;
  }, true);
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
    if (!single) forget();
  }
  // One frame, large.
  function show(number) {
    index = (number + frames.length) % frames.length;
    const img = frames[index].cloneNode();
    img.loading = 'eager';
    stage.replaceChildren(img);
    counter.textContent = (index + 1) + ' / ' + frames.length;
    view(true);
    enlarge(img);
  }
  // A frame with larger copies fills the stage: the small one is there at once, the copy for this screen takes its place
  // when it is ready, and only then the next one starts to load. If it fails, the small one stays.
  let larger;
  function fit(img) {
    if (!img?.dataset.srcset || !stage.clientHeight) return;
    const ratio = img.getAttribute('width') / img.getAttribute('height');
    const width = Math.floor(Math.min(stage.clientWidth, stage.clientHeight * ratio));
    img.style.width = img.sizes = width + 'px';
    img.style.height = width / ratio + 'px';
  }
  function copy(img) {
    const big = document.importNode(img);   // an image of a template does not load
    big.loading = 'eager';
    fit(big);
    big.srcset = big.dataset.srcset;
    return big;
  }
  function forget() {
    larger?.removeAttribute('srcset');
    larger?.removeAttribute('src');
    larger = null;
  }
  async function enlarge(img) {
    if (larger?.dataset.srcset !== img.dataset.srcset) forget();
    if (!img.dataset.srcset) return;
    fit(img);
    const big = larger ||= copy(img), next = frames[(index + 1) % frames.length];
    try {
      await big.decode();
      if (img.isConnected) {
        fit(big);
        img.replaceWith(big);
      }
    } catch {}
    if (larger !== big || !stage.contains(img) && !stage.contains(big)) return;
    larger = next.dataset.srcset ? copy(next) : null;
  }
  new ResizeObserver(() => fit(stage.firstElementChild)).observe(stage);
  // The whole series at once, at the frame the reader came from.
  function showSeries(number) {
    view(false);
    series.children[number].focus({preventScroll: true});
    series.children[number].scrollIntoView({block: 'center'});
  }
  // Make a year work: at the start for the whole page, then for each year that is added.
  function activate(part) {
    for (const link of part.querySelectorAll('.years a, .jump a')) link.onclick = jump;
    for (const album of part.querySelectorAll('[data-total]')) {
      const photos = [...album.querySelectorAll('img'), ...album.querySelector('template').content.querySelectorAll('img')];
      photos.sort((a,b) => a.dataset.frame - b.dataset.frame);
      for (const button of album.querySelectorAll('button')) {
        button.disabled = false;
        button.onclick = () => {
          trigger = button;
          frames = photos;
          dialog.querySelector('#album-title').textContent = album.dataset.title;
          series.replaceChildren(...photos.map((photo, i) => {
            const frame = document.createElement('button');
            const img = photo.cloneNode();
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
    forget();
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
    for (const menu of document.querySelectorAll('.jump[open], .langs[open]')) if (!menu.contains(event.target)) menu.open = false;
  });
  document.addEventListener('keydown', event => {
    const menu = event.key === 'Escape' && document.querySelector('.jump[open], .langs[open]');
    if (!menu) return;
    menu.open = false;
    menu.firstElementChild.focus();
  });
})();
