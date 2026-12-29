#!/usr/bin/env python3
"""The blog at malina.page/posts/ and its preview on the homepage.

  python3 _blog/blog.py add 1350   take one post from the Telegram channel, then build
  python3 _blog/blog.py build      rebuild the pages after editing posts.json

Posts live in posts.json, newest first. Text is plain: a blank line starts a paragraph,
**bold** and [name](https://…) are the only markup. A post without a translation
is shown in Russian. `title`, in the same languages as `text`, puts a heading above the post. `cover` lists the frames to show first; without it, frames go in order.
Jekyll leaves this directory out of the site because its name starts with an underscore.
"""
import hashlib
import json
import re
import subprocess
import sys
import urllib.request
from html import escape
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CHANNEL = 'cod_percolator'
LANGS = ('en', 'es', 'ru')
MONTHS = {
    'en': 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(),
    'es': 'ene feb mar abr may jun jul ago sep oct nov dic'.split(),
    'ru': 'янв. февр. мар. апр. мая июн. июл. авг. сент. окт. нояб. дек.'.split(),
}
LONG = 600     # characters of Russian text: a longer post is an essay
LEAD = 170     # a first paragraph up to this length opens the post in large type
CAPTION = 90   # an album with text up to this length is captioned, not narrated
STACK = ('<svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">'
         '<rect x="5.5" y="2.5" width="12" height="12" rx="2"/><path d="M2 6v9.5A2.5 2.5 0 0 0 4.5 18H14"/></svg>')


# Text

MARKUP = re.compile(r'\[([^\]\n]+)\]\((https?://[^\s()]+)\)|(https?://[^\s<>"]+)|\*\*(.+?)\*\*')


def inline(text):
    """Escape everything; only http(s) links and bold become tags."""
    out, at = '', 0
    for m in MARKUP.finditer(text):
        out += escape(text[at:m.start()])
        at = m.end()
        if m[4]:
            out += f'<strong>{escape(m[4])}</strong>'
        else:
            url = m[2] or m[3].rstrip('.,;:!?)')
            at -= len(m[3]) - len(url) if m[3] else 0
            out += f'<a href="{escape(url)}">{escape(m[1] or url)}</a>'
    return (out + escape(text[at:])).replace('\n', '<br>')


def plain(text):
    return MARKUP.sub(lambda m: m[1] or m[3] or m[4], text)


def paragraphs(text):
    return [p.strip() for p in re.split(r'\n\s*\n', text) if p.strip()]


def has_lead(post):
    return not post.get('title') and len(plain(paragraphs(post['text']['ru'])[0])) <= LEAD


def prose(post, lang):
    out = [f'<h3 class="lead">{escape(title(post, lang))}</h3>'] if post.get('title') else []
    for i, p in enumerate(paragraphs(post['text'].get(lang) or post['text']['ru'])):
        kind = ('lead' if i == 0 and has_lead(post) else 'foot' if p.startswith('*') and not p.startswith('**')
                else 'aside' if re.match(r'p\.\s?[sd]\.', p, re.I) else '')
        out.append(f'<p{f" class={chr(34)}{kind}{chr(34)}" if kind else ""}>{inline(p)}</p>')
    return '\n'.join(out)


def editions(render, post=None, tag='span', cls='edition'):
    """The same piece in three languages; the stylesheet shows one."""
    out = ''
    for lang in LANGS:
        body = render(lang)
        if post and lang != 'ru' and not post['text'].get(lang):
            body = f'<{tag} lang="ru">{body}</{tag}>'
        out += f'<{tag} class="{cls}" lang="{lang}">{body}</{tag}>'
    return out


def day(date, lang):
    y, m, d = date.split('-')
    return f'{int(d)} {MONTHS[lang][int(m) - 1]} {y}'


def stamp(date):
    return f'<time datetime="{date}">{editions(lambda l: day(date, l))}</time>'


def excerpt(post, lang):
    if post.get('title'):
        return title(post, lang)
    text = plain(paragraphs(post['text'].get(lang) or post['text']['ru'])[0])
    return re.split(r'(?<=[.!?])\s', text)[0]


# Layout: every choice follows from the kind of post, its neighbours and the shape of its frames

def ratio(p): return p['w'] / p['h']
def wide(p): return ratio(p) >= 1.2
def tall(p): return ratio(p) < .9


def kind(post):
    n, text = len(post.get('photos', [])), post['text']['ru']
    if n and len(plain(text)) <= CAPTION and 'http' not in text:
        return 'album'
    if n:
        return 'single' if n == 1 else 'story'
    if post.get('reply'):
        return 'reply'
    return 'essay' if len(text) > LONG else 'brief'


def covered(post):
    """Photos in display order: the chosen covers, then the rest."""
    photos = [dict(p, n=i) for i, p in enumerate(post['photos'], 1)]
    first = [photos[n - 1] for n in post.get('cover', [])]
    return first + [p for p in photos if p not in first]


def alt(post, p, lang):
    words = p.get('alt', {})
    return words.get(lang) or words.get('ru') or f'{title(post, lang)} · {p["n"]}'


def img(post, p):
    alts = ' '.join(f'data-{l}="{escape(alt(post, p, l))}"' for l in LANGS)
    return (f'<img data-frame="{p["n"]}" loading="lazy" width="{p["w"]}" height="{p["h"]}" src="photos/{escape(p["file"])}" '
            f'alt="{escape(alt(post, p, "en"))}" {alts}>')


def gallery(post, place):
    """Visible frames as rows of equal height or one frame beside two; the rest wait in a template."""
    ph, used = covered(post), set()

    def frame(p, extra=''):
        used.add(p['n'])
        return (f'<button type="button" class="frame{" wide" if wide(p) else ""}{extra}" style="--r:{ratio(p):.4f}" '
                f'aria-haspopup="dialog" disabled>{img(post, p)}</button>')

    def duo(a, b, c, cls=''):
        k = 1 / ratio(b) + 1 / ratio(c)
        return (f'<div class="duo{cls}" style="--k:{k:.4f};--b:{1 / ratio(a) + k:.4f}">{frame(a)}'
                f'<div class="stack">{frame(b)}{frame(c)}</div></div>')

    def row(photos, cls=''):
        out = ''.join(map(frame, photos))
        # On a phone a wide frame takes the full width; two more must follow it, not one.
        spare = [p for p in ph if p['n'] not in used]
        if len(photos) == 2 and wide(photos[0]) and spare:
            out += frame(spare[0], ' extra')
        return f'<div class="row{cls}">{out}</div>'

    def fill(target, most):
        out = []
        for p in ph:
            if len(out) == most or sum(map(ratio, out)) >= target:
                break
            out.append(p)
        return out

    w, t, cls, cap = [p for p in ph if wide(p)], [p for p in ph if tall(p)], '', ''
    if place == 'beside essay':
        cls = ' high'
        if len(w) > 2 and t:
            grid = row(w[:1]) + duo(t[0], w[1], w[2])
        elif len(t) > 3 and len(w) < 3:
            grid = row(t[:2]) + row(t[2:4])
        else:
            top = 1 if wide(ph[0]) else 2
            grid = row(ph[:top]) + (row(ph[top:top + 2]) if ph[top:] else '')
    elif place == 'story':
        grid = row(fill(2.1, 3))
    elif len(w) > 2 and wide(ph[0]):
        grid = duo(w[0], w[1], w[2], ' big')
    else:
        photos = fill(2.6, 4)
        cap = f' style="--sum:{sum(map(ratio, photos)):.4f}"'
        grid = row(photos, ' quad' if len(photos) == 4 and all(map(tall, photos)) else '')
    rest = ''.join(img(post, p) for p in ph if p['n'] not in used)
    place_name = f'<div class="place">{editions(lambda l: inline(post["text"].get(l) or post["text"]["ru"]), post)}</div>' if kind(post) == 'album' else ''
    n = len(ph)
    count = (f'<button type="button" class="count" aria-haspopup="dialog" disabled>{STACK}'
             f'{editions(lambda l: f"{n} " + photos_word(n, l))}</button>') if n > 1 else ''
    return (f'<div class="gallery"{cap}><div class="prints{cls}">{grid}</div>'
            f'<div class="caption">{place_name}{count}</div><template>{rest}</template></div>')


def photos_word(n, lang):
    if lang == 'ru':
        return 'фото'
    return {'en': 'photo', 'es': 'foto'}[lang] + ('s' if n > 1 else '')


def title(post, lang):
    if post.get('title'):
        return post['title'].get(lang) or post['title']['ru']
    if kind(post) == 'album':
        return plain((post['text'].get(lang) or post['text']['ru']).split('\n')[0])
    return day(post['date'], lang)


def reference(post, posts):
    target = next((p for p in posts if p['id'] == post.get('reply')), None)
    if not target:
        return ''
    label = editions(lambda l: {'en': 'In reply to', 'es': 'En respuesta a', 'ru': 'Ответ на пост от'}[l])
    return (f'<a class="reference" href="#post-{target["id"]}"><span>↳ {label} {stamp(target["date"])}</span>'
            f'{editions(lambda l: escape(excerpt(target, l)), target, cls="edition excerpt")}</a>')


def article(post, posts, before, after, flip):
    k, i, photos = kind(post), post['id'], post.get('photos', [])
    date = f'<a class="source" id="date-{i}" href="#post-{i}">{stamp(post["date"])}</a>'
    text = '' if k == 'album' else editions(lambda l: prose(post, l), post, 'div', 'edition prose')
    ref = reference(post, posts)
    if k == 'album':
        body = date + gallery(post, 'beside essay' if before == 'essay' else 'low')
    elif k == 'story':
        body = f'<div class="copy">{date}{ref}{text}</div>{gallery(post, "story")}'
    elif k == 'single':
        p = covered(post)[0]
        body = (f'<div class="copy">{date}{ref}{text}</div>'
                f'<button type="button" class="frame" aria-haspopup="dialog" disabled>{img(post, p)}</button><template></template>')
    elif k == 'reply' and ref:
        body = f'<div class="context">{date}{ref}</div>{text}'
    else:
        k = 'brief' if k == 'reply' else k
        body = date + text
    cls = k + (' alone' if k in ('essay', 'brief') and after != 'album' else '') + (' flip' if flip else '')
    data = f' data-total="{len(photos)}" ' + ' '.join(f'data-{l}="{escape(title(post, l))}"' for l in LANGS) if photos else ''
    if k == 'single' and tall(photos[0]):
        data += ' data-tall'
    return f'<article class="{cls}" id="post-{i}" aria-labelledby="date-{i}"{data}>\n{body}\n</article>'


def feed(posts, everything=None):
    kinds = [kind(p) for p in posts]
    around = [None, *kinds, None]
    return '\n'.join(
        article(p, everything or posts, around[j], around[j + 2], kinds[j] == 'story' and kinds[:j].count('story') % 2 == 1)
        for j, p in enumerate(posts))


STRIP = '''<section class="year" aria-labelledby="year-{year}">
<div class="strip">
  <h2 id="year-{year}">{year}</h2>
  <div class="translation" lang="en">
    <p aria-live="polite">Machine-translated from Russian</p>
    <div class="languages" role="group" aria-label="Post language" hidden>
      <button type="button" data-lang="en" aria-pressed="true" aria-label="EN, English">EN</button>
      <button type="button" data-lang="es" aria-pressed="false" aria-label="ES, Spanish">ES</button>
      <button type="button" data-lang="ru" aria-pressed="false" aria-label="RU, Russian original">RU</button>
    </div>
  </div>
</div>
<div class="feed">
{feed}
</div>
</section>'''


def blog(posts):
    years = sorted({p['date'][:4] for p in posts}, reverse=True)
    return '\n'.join(STRIP.format(year=y, feed=feed([p for p in posts if p['date'][:4] == y], posts)) for y in years)


# Homepage preview: the newest translated text and the newest other album

def preview(posts):
    ready = [p for p in posts if p['text'].get('en')]
    note = next((p for p in ready if kind(p) != 'album'), None)
    album = next((p for p in ready if len(p.get('photos', [])) > 1 and p is not note), None)
    if not (note or album):
        return ''
    out = ''
    if note:
        first, *more = paragraphs(note['text']['en'])
        if note.get('title'):
            opening, body = title(note, 'en'), [first, *more]
        else:
            opening, body = (first, more) if has_lead(note) else (excerpt(note, 'en'), [first])
        body = body[:2] if body and len(body[0]) < 160 else body[:1]
        words = ''.join(f'\n            <p>{escape(plain(p))}</p>' for p in body)
        out += f'''
          <article class="note" aria-labelledby="opening-{note["id"]}">
            <div class="byline"><time datetime="{note["date"]}">{day(note["date"], "en")}</time><span>Machine-translated from Russian</span></div>
            <h3 class="opening" id="opening-{note["id"]}">{escape(plain(opening))}</h3>{words}
            <a class="read" href="posts/#post-{note["id"]}"><span>Read full post</span><svg width="19" height="16" viewBox="0 0 19 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M0 8h17m-6-6 6 6-6 6"/></svg></a>
          </article>'''
    if album:
        ph = covered(album)
        w, t = [p for p in ph if wide(p)], [p for p in ph if tall(p)]
        trio = len(w) > 1 and t
        shown = [w[0], t[0], w[1]] if trio else ph[:2]
        k = sum(1 / ratio(p) for p in w[:2]) if trio else 0
        style = f' style="--k:{k:.4f};--b:{1 / ratio(t[0]) + k:.4f}"' if trio else ''
        images = ''.join(f'<img src="posts/photos/{escape(p["file"])}" width="{p["w"]}" height="{p["h"]}" style="--r:{ratio(p):.4f}" '
                         f'{"loading=" + chr(34) + "lazy" + chr(34) + " " if i > 1 else ""}alt="{escape(alt(album, p, "en"))}">' for i, p in enumerate(shown))
        out += f'''
          <a class="album" href="posts/#post-{album["id"]}" aria-labelledby="caption-{album["id"]}">
            <span class="prints{" trio" if trio else ""}"{style}>{images}</span>
            <span class="caption" id="caption-{album["id"]}"><span>{escape(title(album, "en"))}</span> <time datetime="{album["date"]}">{day(album["date"], "en")}</time> <span class="count">{STACK}{len(ph)} photos</span></span>
          </a>'''
    return f'''
      <section class="latest" id="posts" aria-labelledby="posts-title">
        <header class="mast">
          <h2 id="posts-title" class="section-title">Posts</h2>
          <a class="all" href="posts/"><span>All posts</span><svg width="26" height="20" viewBox="0 0 26 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M1 10h23m-8-8 8 8-8 8"/></svg></a>
        </header>
        <div class="spread{"" if note and album else " solo"}">{out}
        </div>
      </section>
      '''


def between(text, name, value):
    """Replace what stands between <!-- name --> and <!-- /name -->."""
    new, n = re.subn(rf'(<!-- {name} -->).*?(<!-- /{name} -->)', lambda m: m[1] + value + m[2], text, flags=re.S)
    if n != 1:
        sys.exit(f'index.html: expected one pair of {name} markers, found {n}')
    return new


def version(path):
    return hashlib.md5(path.read_bytes()).hexdigest()[:10]


def build(root=ROOT):
    posts = json.loads((HERE / 'posts.json').read_text())
    posts.sort(key=lambda p: (p['date'], p['id']), reverse=True)
    page = (HERE / 'page.html').read_text()
    for name in ('studio.css', 'style.css', 'posts/style.css', 'posts/posts.js'):
        page = page.replace(f'{{{name}}}', version(root / name))
    (root / 'posts/index.html').write_text(page.replace('{posts}', blog(posts)))
    home = (root / 'index.html').read_text()
    block = preview(posts)
    home = between(home, 'posts', block)
    home = between(home, 'posts-nav', '<a class="posts-link" href="#posts">Posts</a>' if block else '')
    (root / 'index.html').write_text(home)
    print(f'{len(posts)} posts: posts/index.html, index.html')


# Import from the channel's public page

class Message(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text, self.photos, self.date, self.reply, self.video = '', [], None, None, False
        self.depth, self.links, self.emoji = 0, [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get('class') or '').split()
        if tag == 'time' and a.get('datetime'):
            self.date = a['datetime'][:10]
        if tag == 'video':
            self.video = True
        if 'tgme_widget_message_reply' in cls:
            self.reply = a.get('href', '').rpartition('/')[2]
        if 'tgme_widget_message_photo_wrap' in cls:
            self.photos += re.findall(r"background-image:url\('(https://[^']+)'\)", a.get('style') or '')
        if tag == 'div' and (self.depth or 'js-message_text' in cls):
            self.depth += 1
        elif self.depth:
            if tag == 'br':
                self.text += '\n'
            elif tag == 'i':
                self.emoji += 1
            elif tag in ('b', 'strong') and not self.emoji:
                self.text += '**'
            elif tag == 'a':
                self.links.append((a.get('href') or '', len(self.text)))

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == 'div':
            self.depth -= 1
        elif tag == 'i':
            self.emoji -= 1
        elif tag in ('b', 'strong') and not self.emoji:
            self.text += '**'
        elif tag == 'a' and self.links:
            href, start = self.links.pop()
            name = self.text[start:]
            if re.match(r'https?://', href) and name.rstrip('/') != href.rstrip('/'):
                self.text = f'{self.text[:start]}[{name}]({href})'

    def handle_data(self, data):
        if self.depth:
            self.text += data


def tidy(text):
    """Trim lines, keep a caption in one piece, let a short first sentence open a longer post."""
    text = re.sub(r'\n{3,}', '\n\n', '\n'.join(line.strip() for line in text.split('\n'))).strip()
    if len(plain(text)) <= CAPTION:
        return text.replace('\n\n', '\n')
    first, _, rest = text.partition('\n')
    if len(plain(first)) > 120:
        cut = re.match(r'.{10,120}?[.!?](?=\s)', first)
        if cut and 'http' not in cut[0] and cut[0].count('**') % 2 == 0:
            text = f'{cut[0]}\n\n{first[cut.end():].strip()}\n{rest}'
    return text


def fetch(url):
    if not url.startswith('https://'):
        sys.exit(f'refusing {url}')
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
        return r.read()


def shrink(data, path):
    """Resize for the site and drop EXIF, GPS and other metadata."""
    subprocess.run(['magick', 'jpeg:-', '-auto-orient', '-resize', '1600x1600>', '-strip', '-quality', '82', f'webp:{path}'],
                   input=data, check=True)
    size = subprocess.run(['magick', 'identify', '-format', '%w %h', f'webp:{path}'], capture_output=True, text=True, check=True)
    return dict(zip('wh', map(int, size.stdout.split())))


def add(number):
    source = HERE / 'posts.json'
    posts = json.loads(source.read_text())
    if any(p['id'] == number for p in posts):
        sys.exit(f'post {number} is already in posts.json')
    m = Message()
    m.feed(fetch(f'https://t.me/{CHANNEL}/{number}?embed=1&mode=tme').decode())
    if m.video or not m.date or not m.text.strip():
        sys.exit(f'post {number}: ' + ('video is not supported' if m.video else 'no text found'))
    post = {'id': number, 'date': m.date, 'text': {'ru': tidy(m.text)}}
    if m.reply and m.reply.isdigit():
        post['reply'] = int(m.reply)
    if m.photos:
        post['photos'] = []
        for i, url in enumerate(m.photos, 1):
            name = f'{number}-{i:02}.webp'
            post['photos'].append({'file': name, **shrink(fetch(url), ROOT / 'posts/photos' / name)})
    posts = sorted([post, *posts], key=lambda p: (p['date'], p['id']), reverse=True)
    source.write_text(json.dumps(posts, ensure_ascii=False, indent=1) + '\n')
    build()
    print(f'Post {number} added in Russian. To translate it, add "en" and "es" next to "ru" in _blog/posts.json and run build.')


if __name__ == '__main__':
    args = sys.argv[1:]
    if args == ['build']:
        build()
    elif len(args) == 2 and args[0] == 'add' and args[1].isdigit():
        add(int(args[1]))
    else:
        sys.exit(__doc__)
