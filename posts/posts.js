(() => {
  const journal = document.querySelector('.journal');
  const entries = [...journal.querySelectorAll('article')];
  const buttons = journal.querySelectorAll('[data-lang]');
  const translate = (en, es, ru) => ({en, es, ru})[journal.lang];

  // Preserve the current post even when the translations above it reflow.
  function setLanguage(language) {
    if (journal.lang === language) return;
    const y = innerHeight * .32;
    const reading = entries.filter(entry => entry.getBoundingClientRect().top <= y);
    const entry = reading[reading.length - 1] || entries[0];
    const rect = entry.getBoundingClientRect();
    const fraction = Math.max(0, Math.min(1, (y - rect.top) / rect.height));
    const anchor = rect.top + fraction * rect.height;
    const atStart = scrollY === 0;
    journal.lang = language;
    for (const button of buttons) {
      button.setAttribute('aria-pressed', String(button.dataset.lang === language));
    }
    for (const credit of journal.querySelectorAll('.translation p')) {
      credit.textContent = language === 'ru' ? 'Original in Russian' : 'Machine-translated from Russian';
    }
    nameTurns();
    for (const img of journal.querySelectorAll('img')) img.alt = img.dataset[language];
    if (!atStart) {
      const next = entry.getBoundingClientRect();
      window.scrollBy(0, next.top + fraction * next.height - anchor);
    }
  }
  for (const group of journal.querySelectorAll('.languages')) group.hidden = false;
  for (const button of buttons) button.onclick = () => setLanguage(button.dataset.lang);

  // Arrows scroll a reel by the frames in view; a finger does without them.
  function nameTurns() {
    for (const turn of journal.querySelectorAll('.turn')) {
      turn.firstElementChild.ariaLabel = translate('Back','Atrás','Назад');
      turn.lastElementChild.ariaLabel = translate('Forward','Adelante','Вперёд');
    }
  }
  for (const reel of journal.querySelectorAll('.reel')) {
    const turn = reel.parentElement.querySelector('.turn');
    const [left, right] = turn.children;
    const update = () => {
      const end = reel.scrollWidth - reel.clientWidth;
      turn.hidden = end < 2;
      left.disabled = reel.scrollLeft < 2;
      right.disabled = reel.scrollLeft > end - 2;
    };
    left.onclick = () => reel.scrollBy({left: -reel.clientWidth * .8});
    right.onclick = () => reel.scrollBy({left: reel.clientWidth * .8});
    reel.addEventListener('scroll', update, {passive: true});
    new ResizeObserver(update).observe(reel);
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
  for (const album of journal.querySelectorAll('[data-total]')) {
    const photos = [...album.querySelectorAll('img'), ...album.querySelector('template').content.querySelectorAll('img')];
    photos.sort((a,b) => a.dataset.frame - b.dataset.frame);
    for (const button of album.querySelectorAll('.frame, .count')) {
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
})();
