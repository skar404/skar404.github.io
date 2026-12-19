// Arrivals page: the screen switcher and the map video. No libraries and no network calls
// besides the page's own images. Without scripts the page shows the first screen.
(() => {
  'use strict';
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---- Screens ---------------------------------------------------------------
  const screens = {
    days: 'The Passport tab: 13 days left in Thailand, estimated last day Wednesday, December 30.',
    calendar: 'The calendar: April and May colored by country, with a visit to Italy of 22 days.',
    reminders: 'Settings: reminders 2 weeks, 1 week and 1 day before the limit, and where the days come from.',
    map: 'The map: a globe with routes and a list of 8 countries with the days spent in each.',
    share: 'Sharing a travel passport picture: 8 countries, 462 days.'
  };
  const phoneImage = document.querySelector('[data-screen-image]');
  const tabs = [...document.querySelectorAll('[data-screen]')];
  const stage = document.querySelector('.screen-stage');
  // Fetch the other screens once the section is near, so switching is instant.
  if (phoneImage && 'IntersectionObserver' in window) {
    const warm = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      warm.disconnect();
      Object.keys(screens).forEach((name) => { new Image().src = `img/screens/${name}.webp`; });
    }, { rootMargin: '400px' });
    warm.observe(phoneImage);
  }
  tabs.forEach((tab) => tab.addEventListener('click', () => {
    const name = tab.dataset.screen;
    tabs.forEach((t) => t.setAttribute('aria-pressed', String(t === tab)));
    phoneImage.classList.add('is-loading');
    phoneImage.onload = () => phoneImage.classList.remove('is-loading');
    phoneImage.src = `img/screens/${name}.webp`;
    phoneImage.alt = screens[name];
    // On a phone the picture sits above the list: bring it back into view.
    const box = stage.getBoundingClientRect();
    if (box.bottom < 60 || box.top > innerHeight - 60) {
      stage.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'center' });
    }
  }));

  // ---- Map video -------------------------------------------------------------
  // Plays, muted, only while on screen; never by itself when the reader asked for less motion.
  const video = document.querySelector('.map-video');
  const toggle = document.querySelector('.map-toggle');
  if (video && toggle && !reduceMotion && 'IntersectionObserver' in window) {
    video.controls = false;
    toggle.hidden = false;
    let stopped = false;
    const show = (playing) => {
      toggle.textContent = playing ? 'Pause' : 'Play';
      toggle.setAttribute('aria-pressed', String(!playing));
    };
    toggle.addEventListener('click', () => {
      stopped = !video.paused;
      if (stopped) video.pause(); else video.play().catch(() => {});
    });
    video.addEventListener('play', () => show(true));
    video.addEventListener('pause', () => show(false));
    new IntersectionObserver(([e]) => {
      if (e.isIntersecting && !stopped) {
        video.preload = 'auto';
        video.play().catch(() => { video.controls = true; toggle.hidden = true; });
      } else if (!e.isIntersecting) {
        video.pause();
      }
    }, { threshold: 0.35 }).observe(video);
  }
})();
