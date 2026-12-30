#!/usr/bin/env python3
"""Preview of the site with an editor of albums, on this computer only.

  python3 _blog/edit.py [port]     then open /posts/?edit

Each album gets a panel: how many frames, which ones, in what order and rows. Changes go to posts.json,
the rules for all albums to settings.json, and the pages are rebuilt at once.
A post with text also has a line about its own page: on or off, its address and titles.
Without ?edit the pages look exactly as on the site.
"""
import json
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import blog

POSTS, SETTINGS = blog.HERE / 'posts.json', blog.HERE / 'settings.json'
LOCK = threading.Lock()
LIMITS = {'frames': (1, 12), 'size': (.6, 1.6), 'phone': (1, 3), 'page_words': (20, 2000)}


def whole(n, low, high):
    return type(n) is int and low <= n <= high


def change(posts, new):
    """Set the frames of one album; what is left out goes back to automatic."""
    post = next((p for p in posts if p['id'] == new.get('id')), None)
    if not post or set(new) - {'id', 'show', 'rows', 'cover'}:
        raise ValueError('no such post or field')
    n = len(post.get('photos', []))
    show, rows, cover = (new.get(k) for k in ('show', 'rows', 'cover'))
    if show is not None and not whole(show, 1, n):
        raise ValueError('show')
    if rows is not None and not (isinstance(rows, list) and rows and all(whole(r, 1, n) for r in rows) and sum(rows) <= n):
        raise ValueError('rows')
    if cover is not None and not (isinstance(cover, list) and all(whole(c, 1, n) for c in cover) and len(set(cover)) == len(cover)):
        raise ValueError('cover')
    for key, value in (('show', show), ('rows', rows), ('cover', cover)):
        post.pop(key, None)
        if value:
            post[key] = value


def change_page(posts, new):
    """Give the post a page of its own, or keep it in the archive only. An empty slug is made from the title."""
    post = next((p for p in posts if p['id'] == new.get('id')), None)
    if not post or set(new) != {'id', 'page'}:
        raise ValueError('no such post or field')
    page = new['page']
    if page and isinstance(page, dict) and page.get('slug') == '' and isinstance(page.get('title'), dict):
        page['slug'] = blog.slug_of(str(page['title'].get('en')))
    before = post.get('page')
    if before and isinstance(page, dict):   # the panel does not show these two
        page = {**{k: before[k] for k in ('open', 'preview') if k in before}, **page}
    post['page'] = page
    try:
        if page is not False and not isinstance(page, dict):
            raise ValueError('page')
        blog.check_pages(posts)
    except ValueError:
        post['page'] = before
        raise


def settings(new):
    if set(new) != set(LIMITS):
        raise ValueError('settings')
    for key, (low, high) in LIMITS.items():
        if type(new[key]) not in ((int, float) if key == 'size' else (int,)) or not low <= new[key] <= high:
            raise ValueError(key)
    return new


def save(path, value):
    draft = path.with_suffix('.tmp')
    draft.write_text(json.dumps(value, ensure_ascii=False, indent=1) + '\n')
    draft.replace(path)


class Handler(SimpleHTTPRequestHandler):
    def local(self):
        """Only this page may talk to the editor, not another site open in the browser."""
        host = f'localhost:{self.server.server_port}', f'127.0.0.1:{self.server.server_port}'
        origin = self.headers.get('Origin')
        return self.headers.get('Host') in host and origin in (None, *(f'http://{h}' for h in host))

    def reply(self, code, body, kind='application/json'):
        body = body.encode()
        self.send_response(code)
        self.send_header('Content-Type', f'{kind}; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache')
        super().end_headers()

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/__edit.js':
            return self.reply(200, (blog.HERE / 'edit.js').read_text(), 'text/javascript')
        page = blog.ROOT / url.path.strip('/') / 'index.html'
        if 'edit' in parse_qs(url.query, keep_blank_values=True) and '/posts/' in url.path and '..' not in url.path and page.is_file():
            with LOCK:
                state = {'settings': {**blog.DEFAULTS, **json.loads(SETTINGS.read_text())}, 'defaults': blog.DEFAULTS,
                         'posts': {p['id']: {k: p[k] for k in ('show', 'rows', 'cover', 'page') if k in p} for p in json.loads(POSTS.read_text())}}
                html = page.read_text()
            data = json.dumps(state).replace('<', '\\u003c')
            html = html.replace(' data-next>', '>')   # one year at a time: the page reloads after each change
            return self.reply(200, html.replace('</body>', f'<script type="application/json" id="edit-state">{data}</script><script src="/__edit.js" defer></script></body>'), 'text/html')
        super().do_GET()

    def do_POST(self):
        if not self.local() or self.headers.get('Content-Type') != 'application/json':
            return self.reply(403, '{"error": "not from this page"}')
        try:
            new = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length', 0)), 10000)))
            if not isinstance(new, dict):
                raise ValueError('not an object')
            with LOCK:
                if self.path == '/__edit/post':
                    posts = json.loads(POSTS.read_text())
                    change(posts, new)
                    save(POSTS, posts)
                elif self.path == '/__edit/page':
                    posts = json.loads(POSTS.read_text())
                    change_page(posts, new)
                    save(POSTS, posts)
                elif self.path == '/__edit/settings':
                    save(SETTINGS, settings(new))
                else:
                    return self.reply(404, '{}')
                blog.build()
        except (ValueError, TypeError) as e:
            return self.reply(400, json.dumps({'error': str(e)}))
        self.reply(200, '{}')

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 128

    def handle_error(self, request, address):
        if not isinstance(sys.exc_info()[1], ConnectionError):   # a page closed halfway is fine
            super().handle_error(request, address)


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f'http://localhost:{port}/posts/?edit', flush=True)
    Server(('127.0.0.1', port), partial(Handler, directory=str(blog.ROOT))).serve_forever()
