// Panels of the local editor, see edit.py. Never part of the site.
(() => {
  const state = JSON.parse(document.getElementById('edit-state').textContent);
  const make = (tag, props = {}, ...children) => {
    const el = Object.assign(document.createElement(tag), props);
    el.append(...children);
    return el;
  };
  document.head.append(make('style', {textContent: `
    .edit, .edit-all { font: 13px/1.4 var(--studio-sans); letter-spacing: 0; color: #202820; background: #fff; border: 1px solid #d9d6cb; border-radius: 10px; padding: 10px 12px; }
    .edit { grid-column: 1 / -1; margin-top: 14px; box-sizing: border-box; min-width: 0; width: 100%; }
    @media (min-width: 901px) { .story > .edit { margin-top: calc(18px - var(--gutter)); } }
    .edit-line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; }
    .edit-line > label, .edit-line > span { display: inline-flex; align-items: center; gap: 6px; }
    .journal .edit button, .edit-all button { min-width: 34px; min-height: 34px; padding: 0 9px; border: 1px solid #c9c5b8; border-radius: 7px; background: #f8f7f2; font: inherit; color: inherit; cursor: pointer; }
    .journal .edit button:disabled { opacity: .35; }
    .edit select, .edit input { font: inherit; min-height: 34px; }
    .edit input { padding: 0 8px; border: 1px solid #c9c5b8; border-radius: 7px; max-width: 100%; box-sizing: border-box; }
    .edit b { font-weight: 600; }
    .edit i { font-style: normal; color: #6b7069; }
    .edit .hand { color: #a13d26; }
    .edit-frames { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 9px; }
    .journal .edit-frames button { position: relative; padding: 0; min-width: 0; height: 74px; overflow: hidden; opacity: .4; }
    .journal .edit-frames button[aria-pressed=true] { opacity: 1; outline: 2px solid #a13d26; }
    .edit-frames img { display: block; height: 100%; width: auto; }
    .edit-frames span { position: absolute; left: 3px; top: 3px; min-width: 19px; border-radius: 5px; background: #a13d26; color: #fff; font: 600 12px/19px var(--studio-sans); text-align: center; }
    .edit-all { position: fixed; z-index: 9; left: 50%; bottom: 12px; transform: translateX(-50%); width: max-content; max-width: calc(100vw - 24px); box-sizing: border-box; box-shadow: 0 6px 30px rgb(0 0 0 / .16); }
    .edit-phone { position: fixed; z-index: 10; right: 16px; top: 16px; width: 390px; height: min(800px, calc(100vh - 100px)); border: 1px solid #202820; border-radius: 18px; background: #f8f7f2; box-shadow: 0 10px 50px rgb(0 0 0 / .3); }
    body { padding-bottom: 90px; }
  `}));

  // The page is rebuilt on the server and reloaded in place.
  const memory = JSON.parse(sessionStorage.edit || '{}');
  delete sessionStorage.edit;
  async function send(path, body, anchor) {
    const answer = await fetch('/__edit/' + path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).catch(() => null);
    if (!answer?.ok) {
      note.textContent = 'Не сохранилось: ' + (answer ? (await answer.json()).error : 'просмотр не отвечает');
      return;
    }
    anchor ||= [...document.querySelectorAll('article')].find(a => a.getBoundingClientRect().bottom > 100);
    sessionStorage.edit = JSON.stringify({id: anchor.id, top: anchor.getBoundingClientRect().top, phone: phone.isConnected ? phoneTop() : null});
    history.scrollRestoration = 'manual';
    location.replace(location.pathname + '?edit');
  }

  // Every way to break n frames into at most three rows.
  function ways(n, rows = 3) {
    if (rows === 1) return [[n]];
    const out = [[n]];
    for (let first = 1; first < n; first++) for (const rest of ways(n - first, rows - 1)) out.push([first, ...rest]);
    return out;
  }

  // A page of its own for a long post: on or off, the address and the titles.
  for (const article of document.querySelectorAll('article:not(.album)')) {
    const id = Number(article.id.slice(5)), page = state.posts[id].page;
    const field = (name, value, size) => make('input', {value, size, ariaLabel: name, placeholder: name});
    const slug = field('адрес', page?.slug || '', 24), ru = field('заголовок, ru', page?.title?.ru || '', 34), en = field('заголовок, en', page?.title?.en || '', 34);
    article.append(make('div', {className: 'edit', lang: 'ru'}, make('div', {className: 'edit-line'},
      make('span', {}, `№ ${id}`, make('i', {textContent: page ? 'своя страница' : 'только в архиве'})), slug, ru, en,
      make('button', {type: 'button', className: 'edit-page', textContent: page ? 'Сохранить' : 'Сделать страницу',
        onclick: () => send('page', {id, page: {slug: slug.value.trim(), title: {ru: ru.value.trim(), en: en.value.trim()}}}, article)}),
      make('button', {type: 'button', textContent: 'Без страницы', disabled: !page, onclick: () => send('page', {id, page: false}, article)}),
      make('i', {textContent: page ? 'После публикации адрес не менять: на него ссылаются.' : 'Пустой адрес сделаю из английского заголовка.'}))));
  }

  for (const article of document.querySelectorAll('article')) {
    const id = Number(article.id.slice(5));
    const gallery = article.querySelector('.gallery');
    if (!gallery) continue;
    const own = state.posts[id];
    const layout = [...gallery.querySelectorAll('.row')].map(row => row.querySelectorAll('.frame').length);
    const shown = [...gallery.querySelectorAll('.frame img')].map(img => Number(img.dataset.frame));
    const all = [...gallery.querySelectorAll('.frame img'), ...gallery.querySelector('template').content.querySelectorAll('img')]
      .sort((a, b) => a.dataset.frame - b.dataset.frame);
    const manual = own.show || own.rows || own.cover;
    const set = next => send('post', {id, ...next}, article);
    const count = n => set({show: n, cover: own.cover});
    const number = make('b', {textContent: `${shown.length} из ${all.length}`});
    const rows = make('select', {ariaLabel: 'Ряды', onchange: () => rows.value
      ? set({rows: rows.value.split('+').map(Number), cover: own.cover}) : set({show: shown.length, cover: own.cover})},
      make('option', {value: '', textContent: own.rows ? 'авто' : `авто: ${layout.join('+')}`}),
      ...ways(shown.length).map(way => make('option', {value: way.join('+'), textContent: way.join('+'), selected: own.rows?.join() === way.join()})));
    // A click takes a frame out or puts it last; the numbers are the order.
    const pick = frame => {
      const next = shown.includes(frame) ? shown.filter(f => f !== frame) : [...shown, frame];
      if (next.length) set({show: next.length, cover: next});
    };
    article.append(make('div', {className: 'edit', lang: 'ru'},
      make('div', {className: 'edit-line'},
        make('span', {}, `№ ${id}`, make('i', {className: manual ? 'hand' : '', textContent: manual ? 'вручную' : 'авто'})),
        make('span', {}, 'Кадров',
          make('button', {type: 'button', textContent: '−', ariaLabel: 'Меньше кадров', disabled: shown.length < 2, onclick: () => count(shown.length - 1)}), number,
          make('button', {type: 'button', textContent: '+', ariaLabel: 'Больше кадров', disabled: shown.length === all.length, onclick: () => count(shown.length + 1)})),
        make('label', {}, 'Ряды', rows),
        make('button', {type: 'button', className: 'edit-reset', textContent: 'Вернуть авто', disabled: !manual, onclick: () => set({})})),
      make('div', {className: 'edit-frames'}, ...all.map(img => {
        const frame = Number(img.dataset.frame), at = shown.indexOf(frame);
        const button = make('button', {type: 'button', ariaPressed: String(at >= 0), ariaLabel: `Кадр ${frame}`, onclick: () => pick(frame)},
          make('img', {src: img.src, alt: '', loading: 'lazy', width: img.width, height: img.height}));
        button.style.aspectRatio = img.getAttribute('width') / img.getAttribute('height');
        if (at >= 0) button.append(make('span', {textContent: at + 1}));
        return button;
      }))));
  }

  // Rules for every album without its own settings.
  const note = make('span', {className: 'hand', role: 'status'});
  note.style.color = '#a13d26';
  const step = (name, key, by, low, high) => {
    const value = state.settings[key];
    const go = to => send('settings', {...state.settings, [key]: Math.round(to * 10) / 10});
    return make('span', {}, name,
      make('button', {type: 'button', textContent: '−', ariaLabel: name + ', меньше', disabled: value <= low, onclick: () => go(value - by)}),
      make('b', {textContent: String(value).replace('.', ',')}),
      make('button', {type: 'button', textContent: '+', ariaLabel: name + ', больше', disabled: value >= high, onclick: () => go(value + by)}));
  };
  const phone = make('iframe', {className: 'edit-phone', title: 'Телефон'});
  const phoneTop = () => phone.contentWindow.scrollY;
  function showPhone(top) {
    phone.src = location.pathname;
    phone.onload = () => {
      const near = [...document.querySelectorAll('article')].find(a => a.getBoundingClientRect().bottom > 100);
      if (top == null) phone.contentDocument.getElementById(near.id).scrollIntoView();
      else phone.contentWindow.scrollTo(0, top);
    };
    document.body.append(phone);
  }
  document.body.append(make('div', {className: 'edit-all', lang: 'ru'}, make('div', {className: 'edit-line'},
    make('b', {textContent: 'Для всех альбомов'}),
    step('Кадров не больше', 'frames', 1, 1, 12), step('Крупность', 'size', .1, .6, 1.6), step('В ряд на телефоне', 'phone', 1, 1, 3), step('Своя страница от слов', 'page_words', 10, 20, 2000),
    make('button', {type: 'button', textContent: 'Как было', onclick: () => send('settings', state.defaults)}),
    make('button', {type: 'button', textContent: 'Телефон', onclick: () => phone.isConnected ? phone.remove() : showPhone()}), note)));

  for (const a of document.querySelectorAll('a[href^="/"][href*="posts/"]')) a.href = a.getAttribute('href').replace(/#|$/, '?edit$&');
  const entry = memory.id && document.getElementById(memory.id);
  if (entry) scrollBy({top: entry.getBoundingClientRect().top - memory.top, behavior: 'instant'});
  if (memory.phone != null) showPhone(memory.phone);
})();
