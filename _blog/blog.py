#!/usr/bin/env python3
"""The blog at malina.page/posts/ and its preview on the homepage.

  python3 _blog/blog.py add 1350   take one post from the Telegram channel, then build
  python3 _blog/blog.py show 1336 8   show 8 frames of that post in the feed, then build
  python3 _blog/blog.py build      rebuild the pages after editing posts.json
  python3 _blog/edit.py            choose the frames of every post in the browser

Posts live in posts.json, newest first. Text is plain: a blank line starts a paragraph,
**bold**, ~~struck~~, `code`, ``` on its own line around a block of code
and [name](https://…) are the only markup. A post without a translation
is shown in Russian. `title`, in the same languages as `text`, puts a heading above the post;
`name` is only the caption of its photos in the viewer. `cover` lists the frames to show first; without it, frames go in order.
The feed shows as many frames of an album as fit without turning into thumbnails, `show` sets the number by hand,
`rows` such as [2, 3] also sets how they stand; settings.json holds the rules for all the other albums; the whole series opens on click.
The newest two years are at /posts/, every older year has its own page, /posts/2024/;
posts.js adds the next year to the end of the page while the reader scrolls.
Jekyll leaves this directory out of the site because its name starts with an underscore.
"""
import hashlib
import json
import math
import re
import subprocess
import sys
import urllib.request
from html import escape
from html.parser import HTMLParser
from itertools import accumulate, combinations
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
# For albums without their own `show` or `rows`: the most frames in the feed, how large they are (more is larger).
# `phone` is how many frames may stand side by side on a phone, in every album.
DEFAULTS = {'frames': 6, 'size': 1, 'phone': 2}
SETTINGS = dict(DEFAULTS)
HOME = 5       # frames of the album on the homepage
STACK = ('<svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">'
         '<rect x="5.5" y="2.5" width="12" height="12" rx="2"/><path d="M2 6v9.5A2.5 2.5 0 0 0 4.5 18H14"/></svg>')


# Text

MARKUP = re.compile(r'\[([^\]\n]+)\]\((https?://[^\s()]+)\)|(https?://[^\s<>"]+)|\*\*(.+?)\*\*|`([^`\n]+)`|~~(.+?)~~')
BLOCK = re.compile(r'^```\n(.*?)\n```$', re.S | re.M)


def inline(text):
    """Escape everything; only http(s) links, bold, code and struck text become tags."""
    out, at = '', 0
    for m in MARKUP.finditer(text):
        out += escape(text[at:m.start()])
        at = m.end()
        if m[4]:
            out += f'<strong>{inline(m[4])}</strong>'
        elif m[5]:
            out += f'<code>{escape(m[5])}</code>'
        elif m[6]:
            out += f'<s>{inline(m[6])}</s>'
        else:
            url = m[2] or m[3].rstrip('.,;:!?)')
            at -= len(m[3]) - len(url) if m[3] else 0
            out += f'<a href="{escape(url)}">{escape(m[1] or url)}</a>'
    return (out + escape(text[at:])).replace('\n', '<br>')


def plain(text):
    return MARKUP.sub(lambda m: m[1] or m[3] or m[4] or m[5] or m[6], text)


def paragraphs(text):
    out, at = [], 0
    for m in [*BLOCK.finditer(text), None]:
        out += [p.strip() for p in re.split(r'\n\s*\n', text[at:m.start() if m else None]) if p.strip()]
        if m:
            out.append(m[0])
            at = m.end()
    return out or ['']


def has_lead(post):
    return not post.get('title') and len(plain(paragraphs(post['text']['ru'])[0])) <= LEAD


def prose(post, lang):
    out = [f'<h3 class="lead">{escape(title(post, lang))}</h3>'] if post.get('title') else []
    for i, p in enumerate(paragraphs(post['text'].get(lang) or post['text']['ru'])):
        code = BLOCK.fullmatch(p)
        if code:
            out.append(f'<pre><code>{escape(code[1].strip(chr(10)))}</code></pre>')
            continue
        kind = ('lead' if i == 0 and has_lead(post) else 'foot' if p.startswith('*') and not p.startswith('**')
                else 'aside' if re.match(r'p\.\s?[sd]\.|> ', p, re.I) else '')
        p = p[2:] if p.startswith('> ') and kind == 'aside' else p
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
    return (f'<img data-frame="{p["n"]}" loading="lazy" width="{p["w"]}" height="{p["h"]}" src="/posts/photos/{escape(p["file"])}" '
            f'alt="{escape(alt(post, p, "en"))}" {alts}>')


def split(photos, first, rest, share=0):
    """Break photos into rows, in order. A row's height is its width over the sum of ratios,
    so each sum should be near its target: `first` for the opening row, `rest` for the others.
    A frame narrower than `share` of its row is avoided."""
    def cost(row, target):
        total = sum(map(ratio, row))
        return math.log(total / target) ** 2 + (min(map(ratio, row)) < share * total)

    best = [(0, [])]
    for end in range(1, len(photos) + 1):
        best.append(min((
            (best[at][0] + cost(photos[at:end], rest if at else first),
             best[at][1] + [photos[at:end]]) for at in range(end)), key=lambda b: b[0]))
    return best[-1][1]


def rows(layout, frame):
    """Rows of equal height at any number of frames. On a phone each part of a row becomes a row."""
    out = ''
    for row in layout:
        parts = ''.join(f'<span class="part" style="--r:{sum(map(ratio, part)):.4f};--n:{len(part) - 1}">{"".join(map(frame, part))}</span>'
                        for part in split(row, 2.2, 2.2, .25))
        out += f'<span class="row">{parts}</span>'
    return f'<span class="rows">{out}</span>'


# Row targets by the width of the place: a column beside an essay, beside a short text, the full page.
PLACES = {'essay': (1.5, 2.4), 'brief': (3, 4.2), 'story': (2.3, 3.4), 'full': (3.4, 4.4)}


# What keeps frames large: rows, share of the row's width for each frame, sum of ratios in a row,
# height of all rows over their width.
LARGE = {'essay': (3, .28, 3.05, 1.5), 'brief': (2, .28, 3.05, .98), 'story': (2, .28, 3.05, .98), 'full': (2, .18, 4.1, .75)}


def large(photos, place):
    """The most frames, in order, that stay large in this place, broken into even rows."""
    count, share, widest, height = LARGE[place]
    size = SETTINGS['size']
    share, widest, height = share * size, widest / size, height * max(1, size)
    for n in range(min(len(photos), SETTINGS['frames']), 1, -1):
        good = []
        for cuts in (c for k in range(count) for c in combinations(range(1, n), k)):
            layout = [photos[a:b] for a, b in zip((0, *cuts), (*cuts, n))]
            sums = [sum(map(ratio, row)) for row in layout]
            if (max(sums) <= widest and sum(1 / s for s in sums) <= height
                    and all(ratio(p) >= share * s for row, s in zip(layout, sums) for p in row)):
                good.append((max(sums) - min(sums), cuts, layout))
        if good:
            return min(good, key=lambda g: g[:2])[2]
    return split(photos[:min(3, SETTINGS['frames'])], *PLACES[place])


def gallery(post, place):
    """The first frames in rows; the rest wait in a template for the viewer."""
    ph = covered(post)
    if post.get('rows'):
        ends = list(accumulate(post['rows']))
        layout = [ph[a:b] for a, b in zip([0, *ends], ends)]
    else:
        layout = split(ph[:post['show']], *PLACES[place]) if post.get('show') else large(ph, place)
    shown = sum(layout, [])

    def frame(p):
        return f'<button type="button" class="frame" style="--r:{ratio(p):.4f}" aria-haspopup="dialog" disabled>{img(post, p)}</button>'

    # Few or narrow frames stop growing before they fill the screen in height.
    least = min(sum(map(ratio, row)) for row in layout)
    rest = ''.join(img(post, p) for p in ph[len(shown):])
    place_name = f'<div class="place">{editions(lambda l: inline(post["text"].get(l) or post["text"]["ru"]), post)}</div>' if kind(post) == 'album' and post['text']['ru'] else ''
    n = len(ph)
    count = (f'<button type="button" class="count" aria-haspopup="dialog" disabled>{STACK}'
             f'{editions(lambda l: f"{n} " + photos_word(n, l))}</button>') if n > 1 else ''
    return (f'<div class="gallery {place}-album" style="--sum:{least:.4f}">{rows(layout, frame)}'
            f'<div class="caption">{place_name}{count}</div><template>{rest}</template></div>')


def photos_word(n, lang):
    if lang == 'ru':
        return 'фото'
    return {'en': 'photo', 'es': 'foto'}[lang] + ('s' if n > 1 else '')


def title(post, lang):
    words = post.get('title') or post.get('name')
    if words:
        return words.get(lang) or words['ru']
    if kind(post) == 'album' and post['text']['ru']:
        return plain((post['text'].get(lang) or post['text']['ru']).split('\n')[0])
    return day(post['date'], lang)


def recent(posts):
    """The years on the front page of the blog."""
    return sorted({p['date'][:4] for p in posts}, reverse=True)[:2]


def address(post, posts):
    year = post['date'][:4]
    return f'/posts/{"" if year in recent(posts) else year + "/"}#post-{post["id"]}'


def reference(post, posts):
    target = next((p for p in posts if p['id'] == post.get('reply')), None)
    if not target:
        return ''
    label = editions(lambda l: {'en': 'In reply to', 'es': 'En respuesta a', 'ru': 'Ответ на пост от'}[l])
    return (f'<a class="reference" href="{address(target, posts)}"><span>↳ {label} {stamp(target["date"])}</span>'
            f'{editions(lambda l: escape(excerpt(target, l)), target, cls="edition excerpt")}</a>')


def article(post, posts, before, after, flip):
    k, i, photos = kind(post), post['id'], post.get('photos', [])
    date = f'<a class="source" id="date-{i}" href="#post-{i}">{stamp(post["date"])}</a>'
    text = '' if k == 'album' else editions(lambda l: prose(post, l), post, 'div', 'edition prose')
    ref = reference(post, posts)
    if k == 'album':
        body = date + gallery(post, before if before in ('essay', 'brief') else 'full')
    elif k == 'story':
        long = len(post['text']['ru']) > LONG
        body = f'<div class="copy">{date}{ref}{text}</div>{gallery(post, "essay" if long else "story")}'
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
    if k == 'story' and len(post['text']['ru']) > LONG:
        cls = 'story long'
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
  <details class="jump">
    <summary><h2 id="year-{year}">{year}</h2><svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M2 4l4 4 4-4"/></svg></summary>
    <nav aria-label="Jump to a year">{jump}</nav>
  </details>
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


def blog(posts, years):
    top = f'<a href="#top">{editions(lambda l: {"en": "Top", "es": "Arriba", "ru": "Наверх"}[l])} ↑</a>'
    return '\n'.join(STRIP.format(year=y, jump=top + years_nav(posts, [y]), feed=feed([p for p in posts if p['date'][:4] == y], posts)) for y in years)


def years_nav(posts, here):
    """Links to every year; `here` are the years on this page."""
    front, out = recent(posts), ''
    for y in sorted({p['date'][:4] for p in posts}, reverse=True):
        href = f'#year-{y}' if y in here else f'/posts/#year-{y}' if y in front else f'/posts/{y}/'
        out += f'<a href="{href}"{" aria-current=" + chr(34) + "true" + chr(34) if y in here else ""}>{y}</a>'
    return out


def more(posts, here):
    """The link to the next older year; posts.js follows it by itself."""
    older = [y for y in sorted({p['date'][:4] for p in posts}, reverse=True) if y < min(here)]
    if not older:
        return ''
    words = editions(lambda l: {'en': 'Older posts', 'es': 'Entradas anteriores', 'ru': 'Раньше'}[l])
    return f'<a class="more" href="/posts/{older[0]}/" data-next><span>{words}, {older[0]}</span></a>'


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
        body = body[:3] if body and len(body[0]) < 160 else body[:1]
        words = ''.join(f'\n            <p>{escape(plain(p))}</p>' for p in body)
        out += f'''
          <article class="note" aria-labelledby="opening-{note["id"]}">
            <div class="byline"><time datetime="{note["date"]}">{day(note["date"], "en")}</time><span>Machine-translated from Russian</span></div>
            <h3 class="opening" id="opening-{note["id"]}">{escape(plain(opening))}</h3>{words}
            <a class="read" href="{address(note, posts)}"><span>Read full post</span><svg width="19" height="16" viewBox="0 0 19 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M0 8h17m-6-6 6 6-6 6"/></svg></a>
          </article>'''
    if album:
        ph = covered(album)
        images = rows(split(ph[:HOME], 2.2, 4), lambda p: (
            f'<img src="posts/photos/{escape(p["file"])}" width="{p["w"]}" height="{p["h"]}" style="--r:{ratio(p):.4f}" '
            f'alt="{escape(alt(album, p, "en"))}">'))
        out += f'''
          <a class="album" href="{address(album, posts)}" aria-labelledby="caption-{album["id"]}">
            {images}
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
        sys.exit(f'expected one pair of {name} markers, found {n}')
    return new


def version(path):
    return hashlib.md5(path.read_bytes()).hexdigest()[:10]


def build(root=ROOT):
    posts = json.loads((HERE / 'posts.json').read_text())
    posts.sort(key=lambda p: (p['date'], p['id']), reverse=True)
    SETTINGS.update(DEFAULTS, **json.loads((HERE / 'settings.json').read_text()))
    page = (HERE / 'page.html').read_text().replace('{phone}', str(SETTINGS['phone']))
    ids = {p['id'] for p in posts}
    for p in posts:
        if p.get('reply') not in ids:
            p.pop('reply', None)
    for name in ('studio.css', 'style.css', 'posts/style.css', 'posts/posts.js'):
        page = page.replace(f'{{{name}}}', version(root / name))
    front = recent(posts)
    older = sorted({p['date'][:4] for p in posts} - set(front), reverse=True)
    for years in [front, *([y] for y in older)]:
        path = '' if years == front else f'{years[0]}/'
        (root / 'posts' / path).mkdir(exist_ok=True)
        (root / 'posts' / path / 'index.html').write_text(
            page.replace('{stack}', STACK).replace('{path}', path).replace('{title}', f'Posts, {years[0]}' if path else 'Posts')
            .replace('{years}', years_nav(posts, years)).replace('{more}', more(posts, years)).replace('{posts}', blog(posts, years)))
    for old in (root / 'posts').glob('20[0-9][0-9]/index.html'):
        if old.parent.name not in older:
            old.unlink()
    sitemap = root / 'sitemap.xml'
    sitemap.write_text(between(sitemap.read_text(), 'posts', ''.join(f'\n  <url><loc>https://malina.page/posts/{y}</loc></url>' for y in ['', *(y + '/' for y in older)]) + '\n  '))
    home = (root / 'index.html').read_text()
    block = preview(posts)
    home = between(home, 'posts', block)
    home = between(home, 'posts-nav', '<a class="posts-link" href="/posts/">Posts</a>' if block else '')
    (root / 'index.html').write_text(home)
    print(f'{len(posts)} posts: index.html, posts/index.html' + ''.join(f', posts/{y}/index.html' for y in older))


# Import from the channel's public page

WRAP = {'b': '**', 'strong': '**', 'code': '`', 's': '~~', 'del': '~~'}


class Message(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text, self.photos, self.date, self.reply, self.video = '', [], None, None, False
        self.depth, self.links, self.emoji, self.open, self.pre = 0, [], 0, [], False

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
            elif tag == 'pre':
                self.pre = True
                self.text = self.text.rstrip('\n') + '\n\n```\n'
            elif tag in WRAP and not self.emoji and not self.pre:
                self.open.append(len(self.text))
            elif tag == 'a':
                self.links.append((a.get('href') or '', len(self.text)))

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == 'div':
            self.depth -= 1
        elif tag == 'i':
            self.emoji -= 1
        elif tag == 'pre':
            self.pre = False
            self.text = self.text.rstrip('\n') + '\n```\n\n'
        elif tag in WRAP and self.open and not self.emoji and not self.pre:
            start, mark = self.open.pop(), WRAP[tag]
            self.text = self.text[:start] + re.sub(r'(?m)^([ \t]*)(\S.*?)([ \t]*)$', rf'\1{mark}\2{mark}\3', self.text[start:])
        elif tag == 'a' and self.links:
            href, start = self.links.pop()
            name = self.text[start:].strip()
            tail = self.text[start:][len(self.text[start:].rstrip()):]
            href = href.replace('(', '%28').replace(')', '%29')
            if re.match(r'https?://', href) and name.rstrip('/') != href.rstrip('/'):
                self.text = f'{self.text[:start]}[{name}]({href}){tail}' if name else self.text[:start] + tail

    def handle_data(self, data):
        if self.depth:
            self.text += data


def tidy(text):
    """Trim lines, keep a caption in one piece, let a short first sentence open a longer post."""
    text = '\n\n'.join(p if BLOCK.fullmatch(p) else re.sub(r'\n{3,}', '\n\n', '\n'.join(line.strip() for line in p.split('\n'))).strip()
                       for p in re.split(r'(^```\n.*?\n```$)', text, flags=re.S | re.M) if p.strip())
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
    if m.video or not m.date or not (m.text.strip() or m.photos):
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


def show(number, count):
    source = HERE / 'posts.json'
    posts = json.loads(source.read_text())
    post = next((p for p in posts if p['id'] == number), None)
    total = len(post.get('photos', [])) if post else 0
    if total < 2:
        sys.exit(f'post {number}: no album with this number')
    if not 1 <= count <= total:
        sys.exit(f'post {number}: choose from 1 to {total}')
    post['show'] = count
    post.pop('rows', None)
    source.write_text(json.dumps(posts, ensure_ascii=False, indent=1) + '\n')
    build()


if __name__ == '__main__':
    args = sys.argv[1:]
    if args == ['build']:
        build()
    elif len(args) == 2 and args[0] == 'add' and args[1].isdigit():
        add(int(args[1]))
    elif len(args) == 3 and args[0] == 'show' and args[1].isdigit() and args[2].isdigit():
        show(int(args[1]), int(args[2]))
    else:
        sys.exit(__doc__)
