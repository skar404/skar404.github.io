// The page is in English only: its links to the homepage lead to the one the reader came from, such as /ru/.
try {
  const home = (sessionStorage.home || '').split(' ')[1];
  if (home) {
    for (const link of document.links) {
      if (link.origin === location.origin && link.pathname === '/') link.href = home + link.hash;
    }
  }
} catch {}
