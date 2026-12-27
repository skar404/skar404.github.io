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
    for (const img of journal.querySelectorAll('img')) img.alt = img.dataset[language];
    if (!atStart) {
      const next = entry.getBoundingClientRect();
      window.scrollBy(0, next.top + fraction * next.height - anchor);
    }
  }
  for (const group of journal.querySelectorAll('.languages')) group.hidden = false;
  for (const button of buttons) button.onclick = () => setLanguage(button.dataset.lang);

  const dialog = journal.querySelector('dialog');
  const stage = dialog.querySelector('.stage');
  const counter = dialog.querySelector('[role=status]');
  const [previous, next] = dialog.querySelectorAll('.controls button');
  let frames, index, trigger;
  function show(number) {
    index = (number + frames.length) % frames.length;
    const img = frames[index].cloneNode();
    img.alt = img.dataset[journal.lang];
    img.loading = 'eager';
    stage.replaceChildren(img);
    counter.textContent = (index + 1) + ' / ' + frames.length;
  }
  for (const album of journal.querySelectorAll('[data-total]')) {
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
        dialog.querySelector('.controls').hidden = photos.length === 1;
        show(Number(button.querySelector('img')?.dataset.frame || 1) - 1);
        dialog.showModal();
      };
    }
  }
  previous.onclick = () => show(index - 1);
  next.onclick = () => show(index + 1);
  dialog.onkeydown = event => {
    if (event.key === 'ArrowRight') next.click();
    if (event.key === 'ArrowLeft') previous.click();
  };
  let start;
  stage.ontouchstart = event => { start = event.touches.length === 1 ? event.touches[0] : null; };
  stage.ontouchend = event => {
    if (!start) return;
    const end = event.changedTouches[0];
    const dx = end.clientX - start.clientX;
    if (Math.abs(dx) > Math.max(45, Math.abs(end.clientY - start.clientY))) show(index + (dx < 0 ? 1 : -1));
    start = null;
  };
  dialog.onclose = () => {
    stage.replaceChildren();
    trigger.focus({preventScroll: true});
  };
})();
