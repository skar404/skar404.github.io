#!/usr/bin/env python3
"""The homepage, the blog at /posts/ and the 404 page of malina.page, in every language of words/.

  python3 _blog/blog.py add 1350   take one post from the Telegram channel, then build
  python3 _blog/blog.py show 1336 8   show 8 frames of that post in the feed, then build
  python3 _blog/blog.py build      rebuild the pages after editing posts.json
  python3 _blog/edit.py            choose the frames of every post in the browser

English pages stand at the root, the others under their code: /de/, /de/posts/2024/. words/de.json holds the words of the
interface; a new file there adds a language. A file without the words of the blog (such as "months") adds only the homepage
and the 404 page; their links to the posts lead to the English blog. projects.json holds the names, icons and links of the projects, once for all languages.
Pages are made from home.html, page.html, post.html and 404.html.

Search engines get only INDEXED_LOCALES, below: to bring a language back, add it there and build. The other languages stay on
the site and in the menu, but are noindex and out of the sitemaps and hreflang.

Posts live in posts.json, newest first. Text is plain: a blank line starts a paragraph,
**bold**, ~~struck~~, `code`, ``` on its own line around a block of code, ### before a heading
and [name](https://…) are the only markup. `![3-5,8] caption` as a paragraph of its own puts these frames
between the paragraphs; the others open with the series. A post without a translation is shown in Russian. `title`, in the same languages as `text`, puts a heading above the post;
`name` is only the caption of its photos in the viewer. `large` in a photo lists the long sides of its larger copies, [1200, 2000] for 1347-01-1200.webp and
1347-01-2000.webp: the pages stay light, and an opened frame fills the screen. `cover` lists the frames to show first; without it, frames go in order.
The feed shows as many frames of an album as fit without turning into thumbnails, `show` sets the number by hand,
`rows` such as [2, 3] also sets how they stand; settings.json holds the rules for all the other albums; the whole series opens on click.
The newest two years are at /posts/, every older year has its own page, /posts/2024/;
posts.js adds the next year to the end of the page while the reader scrolls.
A post of page_words words or more in Russian (settings.json) also has a page of its own in PAGE_LOCALES, /posts/<slug>/, and the
archive there shows only its beginning. `page` holds the slug and the title, {"slug": "coffee-ritual", "title": {"ru": …, "en": …}}:
build fills it in for a new post from its first line, so check it before publishing; later the slug stays, as links lead to it.
`"open": true` in `page` shows the whole post in the archive too; `"preview": [1, 6]` puts these frames beside the beginning of a folded one.
`"page": false` keeps a long post in the archive only, a `page` written by hand gives one to a short post.
Jekyll leaves this directory out of the site because its name starts with an underscore.
"""
import hashlib
import json
import math
import re
import subprocess
import sys
import unicodedata
import urllib.request
from html import escape
from datetime import datetime, timezone
from email.utils import format_datetime
from html.parser import HTMLParser
from itertools import accumulate, combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CHANNEL = 'cod_percolator'
FIRST = 'en', 'be', 'uk', 'es', 'de', 'fr', 'pt-BR', 'ja', 'zh-Hans', 'ru'   # the order of the menu, see _docs/languages.md
WORDS = {f.stem: json.loads(f.read_text()) for f in (HERE / 'words').glob('*.json')}
LIKE = {l: words.pop('like') for l, words in WORDS.items() if 'like' in words}   # a regional variant: only the words that differ
LANGS = tuple(sorted((l for l in WORDS if 'months' in WORDS[l]), key=lambda l: (FIRST.index(l) if l in FIRST else len(FIRST), WORDS[l]['language'])))
LANGS = tuple(l for l in LANGS if l not in LIKE)
for l, base in LIKE.items():
    WORDS[l] = {**WORDS[base], **WORDS[l], 'apps': {**WORDS[base]['apps'], **WORDS[l].get('apps', {})}}
near = lambda langs: tuple(v for l in langs for v in (l, *sorted((v for v in LIKE if LIKE[v] == l), key=lambda v: WORDS[v]['language'])))
MAIN = near(LANGS)   # the first group of the menu; the second has only the homepage and the 404 page
REST = near(sorted(set(WORDS) - set(LANGS) - set(LIKE), key=lambda l: WORDS[l]['language']))
HOMES = MAIN + REST
BLOG = {l: l if l in LANGS else LIKE[l] if LIKE.get(l) in LANGS else 'en' for l in HOMES}   # the language of the blog for a homepage
RTL = 'ar', 'ar-EG', 'he', 'ur', 'pa-Arab'
INDEXED_LOCALES = 'en', 'ru'   # the languages for search engines, see above; fil, pcm and yue cannot be in hreflang
PAGE_LOCALES = 'en', 'ru'      # the languages in which a long post has a page of its own
ENGLISH_ONLY = 'zorro/', 'zorro/support.html', 'photo-lab/', 'photo-lab/support.html'   # other pages in the sitemap; no policies
SITE = 'https://malina.page'
PERSON = SITE + '/#person'     # one @id for the homepage and the posts
PROFILES = ['https://github.com/skar404', 'https://mastodon.social/@den_malin', 'https://t.me/denis_malin']
SHARE = '/img/og.jpg'          # the picture of a link to a page without photos
FEED = 30                      # posts in feed.xml
PAGE_WORDS = {
    'en': {'full': 'Read in full', 'newer': 'Newer', 'earlier': 'Earlier', 'beside': 'Other posts', 'year': 'Posts by Denis Malin from {year}: ',
           'and': ' and {n} more.', 'all': 'notes and photos, {n} in all.', 'quote': '“{}”'},
    'ru': {'full': 'Читать полностью', 'newer': 'Новее', 'earlier': 'Раньше', 'beside': 'Другие посты', 'year': 'Посты Дениса Малина за {year} год: ',
           'and': ' и ещё {n}.', 'all': 'заметки и фотографии, всего {n}.', 'quote': '«{}»'},
}
UPRIGHT = *RTL, *'ja zh-Hans zh-Hant yue ko hy ka bn hi mr ne gu pa or ta te kn ml th'.split()   # no italics, no tight setting
LONG = 600     # characters of Russian text: a longer post is an essay
LEAD = 170     # a first paragraph up to this length opens the post in large type
CAPTION = 90   # an album with text up to this length is captioned, not narrated
# For albums without their own `show` or `rows`: the most frames in the feed, how large they are (more is larger).
# `phone` is how many frames may stand side by side on a phone, in every album.
DEFAULTS = {'frames': 6, 'size': 1, 'phone': 2, 'page_words': 100}
SETTINGS = dict(DEFAULTS)
HOME = 5       # frames of the album on the homepage
STACK = ('<svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">'
         '<rect x="5.5" y="2.5" width="12" height="12" rx="2"/><path d="M2 6v9.5A2.5 2.5 0 0 0 4.5 18H14"/></svg>')


# Text

MARKUP = re.compile(r'\[([^\]\n]+)\]\((https?://[^\s()]+)\)|(https?://[^\s<>"\u3000-\u303f\uff00-\uff60]+)|\*\*(.+?)\*\*|`([^`\n]+)`|~~(.+?)~~')
FRAMES = re.compile(r'!\[([\d,-]+)\][ \n]?(.*)', re.S)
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


def text_of(post, lang):
    """The text in this language, or the Russian original."""
    return post['text'].get(lang) or post['text']['ru']


def original(post, lang):
    """The mark of a text that has no translation yet."""
    return '' if lang == 'ru' or post['text'].get(lang) else ' lang="ru"'


# Long posts have pages of their own

def words_in(text):
    return len([w for w in plain(re.sub(r'!\[[\d,-]+\]', '', text)).split() if re.search(r'\w', w)])


def page_of(post, lang):
    """The slug and the title, if the post has a page in this language."""
    return (post.get('page') or None) if lang in PAGE_LOCALES else None


def folded(post, lang):
    """The feed shows only the beginning of a post with a page, unless its page says "open": true."""
    page = page_of(post, lang)
    return bool(page) and not page.get('open')


def face(post, lang):
    """The kind of a post in the feed. A folded one is short; "preview": [1, 9, 6] puts these frames beside it."""
    return kind(post) if not folded(post, lang) else 'story' if post['page'].get('preview') else 'brief'


def slug_of(text):
    text = re.sub("['’]", '', unicodedata.normalize('NFKD', text)).encode('ascii', 'ignore').decode()
    out = ''
    for word in re.findall(r'[a-z0-9]+', text.lower()):
        if len(out) + len(word) > 50:
            break
        out += ('-' if out else '') + word
    return out


def first_line(post, lang):
    """A title for a new post: its own, or the first sentence."""
    if post.get('title'):
        return title(post, lang)
    first = next(p for p in paragraphs(text_of(post, lang)) if not FRAMES.fullmatch(p) and not BLOCK.fullmatch(p))
    line = re.split(r'(?<=[.!?])\s', plain(first).split('\n')[0].lstrip('> '))[0]
    return shorten(line, 90).rstrip('.:')


def settle(posts):
    """Give a page to every new long post. Returns the posts that got one."""
    new = [p for p in posts if 'page' not in p and words_in(p['text']['ru']) >= SETTINGS['page_words'] and all(p['text'].get(l) for l in PAGE_LOCALES)]
    for post in new:
        taken = {'photos', 'share', *(p['page']['slug'] for p in posts if p.get('page'))}
        base = slug = slug_of(first_line(post, 'en')) or f'post-{post["id"]}'
        slug = base = f'post-{base}' if base.isdigit() else base
        for n in range(2, 99):
            if slug not in taken:
                break
            slug = f'{base}-{n}'
        post['page'] = {'slug': slug, 'title': {l: first_line(post, l) for l in PAGE_LOCALES}}
    return new


def check_pages(posts):
    """A slug is lowercase Latin and never a number: /posts/2024/ is a year."""
    slugs = []
    for p in posts:
        page = p.get('page')
        if page is None or page is False:
            continue
        if (not isinstance(page, dict) or set(page) - {'open', 'preview'} != {'slug', 'title'} or page.get('open', True) is not True
                or 'preview' in page and not (isinstance(page['preview'], list) and page['preview'] and all(type(n) is int and 1 <= n <= len(p.get('photos', [])) for n in page['preview'])) or not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', str(page['slug'])) or page['slug'].isdigit() or page['slug'] in ('photos', 'share')
                or not isinstance(page['title'], dict) or set(page['title']) != set(PAGE_LOCALES) or not all(isinstance(t, str) and t.strip() for t in page['title'].values())
                or not all(p['text'].get(l) for l in PAGE_LOCALES)):
            raise ValueError(f'post {p["id"]}: page needs a slug such as coffee-ritual and a title in {", ".join(PAGE_LOCALES)}')
        slugs.append(page['slug'])
    if len(set(slugs)) != len(slugs):
        raise ValueError(f'two posts have one slug: {sorted(s for s in slugs if slugs.count(s) > 1)[0]}')


def shorten(text, limit):
    """Cut at a word."""
    text = ' '.join(text.split())
    return text if len(text) <= limit else text[:limit].rsplit(' ', 1)[0].rstrip(' ,;:.—-') + '…'


def body(post, lang):
    """The paragraphs of a post with a page, without a first line that only repeats the title."""
    bare = lambda text: re.sub(r'\W+', '', plain(text)).casefold()
    first, *more = paragraphs(text_of(post, lang))
    return more if more and (re.fullmatch(r'\*\*[^*]+\*\*', first) or bare(first) == bare(title(post, lang))) else [first, *more]


def summary(post, lang):
    """The beginning of the text, for search engines and links."""
    parts = [plain(re.sub(r'(?m)^> ', '', p)) for p in body(post, lang) if not (FRAMES.fullmatch(p) or BLOCK.fullmatch(p) or p.startswith('### '))]
    parts = [re.sub(r'\n[-–] ?', ', ', re.sub(r':\s*\n[-–] ?', ': ', re.sub(r'^[-–] ?', '', p))) for p in parts]   # a list in one line
    return shorten(' '.join(p if re.search(r'[.!?:…]$', p) else p + '.' for p in parts), 155)


def prose(post, lang, full=False):
    page = page_of(post, lang)
    out = [f'<h3 class="lead">{escape(title(post, lang))}</h3>'] if post.get('title') and not page else []
    parts = body(post, lang) if page else paragraphs(text_of(post, lang))
    if page and not full:
        out = [f'<h3 class="lead"><a href="{permalink(post, [], lang)}">{escape(title(post, lang))}</a></h3>']
    if folded(post, lang) and not full:
        parts = [next(p for p in parts if not FRAMES.fullmatch(p) and not p.startswith('### '))]
    heading = 'h2' if full else 'h4'
    for i, p in enumerate(parts):
        code, frames = BLOCK.fullmatch(p), FRAMES.fullmatch(p)
        if code:
            out.append(f'<pre><code>{escape(code[1].strip(chr(10)))}</code></pre>')
            continue
        if frames:
            out.append(figure(post, frames[1], frames[2], lang))
            continue
        if p.startswith('### '):
            out.append(f'<{heading}>{inline(p[4:])}</{heading}>')
            continue
        kind = ('lead' if i == 0 and has_lead(post) and not page else 'foot' if p.startswith('*') and not p.startswith('**')
                else 'aside' if re.match(r'p\.\s?[sd]\.|> ', p, re.I) else '')
        p = p[2:] if p.startswith('> ') and kind == 'aside' else p
        out.append(f'<p{f" class={chr(34)}{kind}{chr(34)}" if kind else ""}>{inline(p)}</p>')
    if folded(post, lang) and not full:
        out.append(f'<p><a class="full" href="{permalink(post, [], lang)}" aria-label="{PAGE_WORDS[lang]["full"]}: {escape(title(post, lang))}">{PAGE_WORDS[lang]["full"]}</a></p>')
    return '\n'.join(out)


def day(date, lang):
    y, m, d = map(int, date.split('-'))
    words = WORDS[lang]
    return words['date'].format(y=y, n=m, d=d, m=words['months'][m - 1] if words['months'] else m)


def stamp(date, lang):
    return f'<time datetime="{date}">{day(date, lang)}</time>'


def excerpt(post, lang):
    if post.get('title') or page_of(post, lang):
        return title(post, lang)
    return re.split(r'(?<=[.!?])\s|(?<=[。！？])', plain(paragraphs(text_of(post, lang))[0]))[0]


def link(lang, path=''):
    return f'/{"" if lang == "en" else lang + "/"}{path}'


# Layout: every choice follows from the kind of post, its neighbours and the shape of its frames

def ratio(p): return p['w'] / p['h']
def wide(p): return ratio(p) >= 1.2
def tall(p): return ratio(p) < .9


def kind(post):
    n, text = len(post.get('photos', [])), post['text']['ru']
    if n and '![' in text:
        return 'report'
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


def larger(p):
    """The larger copies of a frame, `large` in posts.json; posts.js takes one of them when the frame is opened."""
    if not p.get('large'):
        return ''
    copies = [(p['file'].replace('.webp', f'-{side}.webp'), round(p['w'] * side / max(p['w'], p['h']))) for side in p['large']]
    return ' data-srcset="' + ', '.join(f'/posts/photos/{escape(name)} {width}w' for name, width in [(p['file'], p['w']), *copies]) + '"'


def img(post, p, lang):
    return (f'<img data-frame="{p["n"]}"{larger(p)} loading="lazy" width="{p["w"]}" height="{p["h"]}" src="/posts/photos/{escape(p["file"])}" '
            f'alt="{escape(alt(post, p, lang))}">')


def button(post, p, lang):
    return f'<button type="button" class="frame" style="--r:{ratio(p):.4f}" aria-haspopup="dialog" disabled>{img(post, p, lang)}</button>'


def chosen(numbers):
    """'3-5,8' is 3, 4, 5 and 8."""
    ends = [part.partition('-') for part in numbers.split(',')]
    return [n for a, _, b in ends for n in range(int(a), int(b or a) + 1)]


def figure(post, numbers, caption, lang):
    """Frames between the paragraphs of a report."""
    photos = covered(post)
    layout = split([next(p for p in photos if p['n'] == n) for n in chosen(numbers)], 3.4, 3.4)
    least = min(sum(map(ratio, row)) for row in layout)
    return (f'<figure style="--sum:{least:.4f}">{rows(layout, lambda p: button(post, p, lang))}'
            f'{f"<figcaption>{inline(caption)}</figcaption>" if caption else ""}</figure>')


def series(post, shown, lang):
    """What opens the whole series: the number of photos, and the frames that are not on the page."""
    photos = covered(post)
    count = (f'<button type="button" class="count" aria-haspopup="dialog" disabled>{STACK}'
             f'<span>{WORDS[lang]["photos"].format(n=len(photos))}</span></button>') if len(photos) > 1 else ''
    return count, '<template>' + ''.join(img(post, p, lang) for p in photos if p['n'] not in shown) + '</template>'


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


def gallery(post, place, lang='en'):
    """The first frames in rows; the rest wait in a template for the viewer."""
    ph = covered(post)
    if post.get('rows'):
        ends = list(accumulate(post['rows']))
        layout = [ph[a:b] for a, b in zip([0, *ends], ends)]
    else:
        layout = split(ph[:post['show']], *PLACES[place]) if post.get('show') else large(ph, place)
    # Few or narrow frames stop growing before they fill the screen in height.
    least = min(sum(map(ratio, row)) for row in layout)
    name = f'<div class="place"{original(post, lang)}>{inline(text_of(post, lang))}</div>' if kind(post) == 'album' and place != 'story' and post['text']['ru'] else ''
    count, rest = series(post, {p['n'] for row in layout for p in row}, lang)
    return (f'<div class="gallery {place}-album" style="--sum:{least:.4f}">{rows(layout, lambda p: button(post, p, lang))}'
            f'<div class="caption">{name}{count}</div>{rest}</div>')


def title(post, lang):
    page = page_of(post, lang)
    words = page['title'] if page else post.get('title') or post.get('name')
    if words:
        return words.get(lang) or words['ru']
    if kind(post) == 'album' and post['text']['ru']:
        return plain(text_of(post, lang).split('\n')[0])
    return day(post['date'], lang)


def recent(posts):
    """The years on the front page of the blog."""
    return sorted({p['date'][:4] for p in posts}, reverse=True)[:2]


def address(post, posts, lang='en'):
    year = post['date'][:4]
    return link(lang, f'posts/{"" if year in recent(posts) else year + "/"}#post-{post["id"]}')


def permalink(post, posts, lang='en'):
    """The page of the post, or its place in the archive."""
    page = page_of(post, lang)
    return link(lang, f'posts/{page["slug"]}/') if page else address(post, posts, lang)


def reference(post, posts, lang):
    target = next((p for p in posts if p['id'] == post.get('reply')), None)
    if not target:
        return ''
    return (f'<a class="reference" href="{address(target, posts, lang)}"><span>↳ {WORDS[lang]["reply"]} {stamp(target["date"], lang)}</span>'
            f'<span class="excerpt"{original(target, lang)}>{escape(excerpt(target, lang))}</span></a>')


def article(post, posts, before, after, flip, lang, full=False):
    k, i, photos = kind(post), post['id'], post.get('photos', [])
    preview = not full and folded(post, lang) and post['page'].get('preview')
    if preview:
        k, post = 'story', {**post, 'cover': preview, 'show': len(preview)}
    elif folded(post, lang) and not full:   # only the beginning: the photos are on the page of the post
        k, photos = 'brief', []
    elif full and k == 'album':
        k = 'story'
    date = f'<a class="source" id="date-{i}" href="#post-{i}">{stamp(post["date"], lang)}</a>'
    text = '' if k == 'album' else f'<div class="prose"{original(post, lang)}>{prose(post, lang, full)}</div>'
    ref = reference(post, posts, lang)
    long = len(post['text']['ru']) > LONG and not preview
    if k == 'album':
        body = date + gallery(post, before if before in ('essay', 'brief') else 'full', lang)
    elif k == 'report':
        count, rest = series(post, {n for m in re.finditer(r'!\[([\d,-]+)\]', text_of(post, lang)) for n in chosen(m[1])}, lang)
        body = f'{date}{ref}{text}<div class="caption">{count}</div>{rest}'
    elif k == 'story':
        body = f'<div class="copy">{date}{ref}{text}</div>{gallery(post, "essay" if long else "story", lang)}'
    elif k == 'single':
        body = f'<div class="copy">{date}{ref}{text}</div>{button(post, covered(post)[0], lang)}<template></template>'
    elif k == 'reply' and ref:
        body = f'<div class="context">{date}{ref}</div>{text}'
    else:
        k = 'brief' if k == 'reply' else k
        body = date + text
    cls = k + (' alone' if k in ('essay', 'brief') and after != 'album' else '') + (' flip' if flip else '')
    if k == 'story' and long:
        cls = 'story long'
    data = f' data-total="{len(photos)}" data-title="{escape(title(post, lang))}"' if photos else ''
    if k == 'single' and tall(photos[0]):
        data += ' data-tall'
    return f'<article class="{cls}" id="post-{i}" aria-labelledby="{"title" if full else f"date-{i}"}"{data}>\n{body}\n</article>'


def feed(posts, everything=None, lang='en'):
    kinds = [face(p, lang) for p in posts]
    around = [None, *kinds, None]
    return '\n'.join(
        article(p, everything or posts, around[j], around[j + 2], kinds[j] == 'story' and kinds[:j].count('story') % 2 == 1, lang)
        for j, p in enumerate(posts))


STRIP = '''<section class="year" aria-labelledby="year-{year}">
<div class="strip">
  <details class="jump">
    <summary><h2 id="year-{year}">{year}</h2><svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M2 4l4 4 4-4"/></svg></summary>
    <nav aria-label="{words[jump]}">{jump}</nav>
  </details>
  {credit}
</div>
<div class="feed">
{feed}
</div>
</section>'''


def blog(posts, years, lang='en'):
    words = WORDS[lang]
    top = f'<a href="#top">{words["top"]} ↑</a>'
    credit = '' if lang == 'ru' else (f'<p class="translation"><span>{words["machine"]}</span> '
                                      f'<a href="/ru/posts/" hreflang="ru">{words["original"]}</a></p>')
    return '\n'.join(STRIP.format(year=y, words=words, credit=credit, jump=top + years_nav(posts, [y], lang),
                                  feed=feed([p for p in posts if p['date'][:4] == y], posts, lang)) for y in years)


def years_nav(posts, here, lang='en'):
    """Links to every year; `here` are the years on this page."""
    front, out = recent(posts), ''
    for y in sorted({p['date'][:4] for p in posts}, reverse=True):
        href = f'#year-{y}' if y in here else link(lang, f'posts/#year-{y}' if y in front else f'posts/{y}/')
        out += f'<a href="{href}"{" aria-current=" + chr(34) + "true" + chr(34) if y in here else ""}>{y}</a>'
    return out


def more(posts, here, lang='en'):
    """The link to the next older year; posts.js follows it by itself."""
    older = [y for y in sorted({p['date'][:4] for p in posts}, reverse=True) if y < min(here)]
    if not older:
        return ''
    return f'<a class="more" href="{link(lang, f"posts/{older[0]}/")}" data-next><span>{WORDS[lang]["older"]}, {older[0]}</span></a>'


# Homepage preview: the newest translated text and the newest other album

def preview(posts, lang='en'):
    """Two posts. A language without a blog shows them in English, a regional variant in its language."""
    own, mark = WORDS[lang], ''
    if BLOG[lang] == 'en' and lang.split('-')[0] != 'en':
        mark, lang = f'<span lang="{lang}"{" dir=" + chr(34) + "rtl" + chr(34) if lang in RTL else ""}>{own["in_english"]}</span>', 'en'
    lang = BLOG[lang]
    words = WORDS[lang]
    ready = [p for p in posts if p['text'].get(lang)]
    note = next((p for p in ready if kind(p) != 'album'), None)
    album = next((p for p in ready if len(p.get('photos', [])) > 1 and p is not note), None)
    if not (note or album):
        return ''
    out, machine = '', mark or ('' if lang == 'ru' else f'<span>{words["machine"]}</span>')
    if note:
        first, *more = paragraphs(note['text'][lang])
        if note.get('title') or page_of(note, lang):
            opening, body = title(note, lang), [first, *more]
        else:
            opening, body = (first, more) if has_lead(note) else (excerpt(note, lang), [first])
        body = body[:3] if body and len(body[0]) < 160 else body[:1]
        text = ''.join(f'\n            <p>{escape(plain(p))}</p>' for p in body)
        out += f'''
          <article class="note" aria-labelledby="opening-{note["id"]}">
            <div class="byline"><time datetime="{note["date"]}">{day(note["date"], lang)}</time>{machine}</div>
            <h3 class="opening" id="opening-{note["id"]}">{escape(plain(opening))}</h3>{text}
            <a class="read" href="{permalink(note, posts, lang)}"><span>{words["read"]}</span><svg width="19" height="16" viewBox="0 0 19 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M0 8h17m-6-6 6 6-6 6"/></svg></a>
          </article>'''
    if album:
        ph = covered(album)
        images = rows(split(ph[:HOME], 2.2, 4), lambda p: (
            f'<img src="/posts/photos/{escape(p["file"])}" loading="lazy" width="{p["w"]}" height="{p["h"]}" style="--r:{ratio(p):.4f}" '
            f'alt="{escape(alt(album, p, lang))}">'))
        out += f'''
          <a class="album" href="{permalink(album, posts, lang)}" aria-labelledby="caption-{album["id"]}">
            {images}
            <span class="caption" id="caption-{album["id"]}"><span>{escape(title(album, lang))}</span> <time datetime="{album["date"]}">{day(album["date"], lang)}</time> <span class="count">{STACK}{words["photos"].format(n=len(ph))}</span></span>
          </a>'''
    return f'''
      <section class="latest" id="posts" aria-labelledby="posts-title">
        <header class="mast">
          <h2 id="posts-title" class="section-title">{own["posts"]}</h2>
          <a class="all" href="{link(lang, "posts/")}"><span>{own["all_posts"]}</span><svg width="26" height="20" viewBox="0 0 26 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M1 10h23m-8-8 8 8-8 8"/></svg></a>
        </header>
        <div class="spread{"" if note and album else " solo"}"{' lang="en" dir="ltr"' if mark else ""}>{out}
        </div>
      </section>
      '''


# The rest of the pages

def projects(lang, soon):
    """The cards of the projects: the released ones, or those in development."""
    words, out = WORDS[lang], ''
    for p in json.loads((HERE / 'projects.json').read_text()):
        if p.get('soon', False) != soon:
            continue
        subtitle, text = words['apps'][p['id']]
        known = p.get('languages', [])
        url = p['url'] + (lang + '/' if lang != 'en' and (known == 'all' or lang in known) else '')
        anchor, inner = (f' id="{a}"' if a else '' for a in [*p.get('anchors', []), '', ''][:2])
        devices = p['devices'] + (f' · {words["in_english"]}' if p.get('english') and lang.split('-')[0] != 'en' else '')
        links = ''.join(f'<a href="{escape(to)}">{words.get(name, name)}</a>' for name, to in p['links'])
        arrow = '' if soon else '<span class="visit-arrow" aria-hidden="true">↗</span>'
        out += f'''
          <article class="project {p["id"]}"{anchor}>
            <a class="project-link"{inner} href="{escape(url)}">
              <div class="art" aria-hidden="true"><img src="{escape(p["icon"])}"{" loading=" + chr(34) + "lazy" + chr(34) if p.get("soon") else ""} alt="" width="{p["size"]}" height="{p["size"]}"></div>
              <h3>{escape(p["name"])}<span class="subtitle"><span class="sr-only">: </span>{escape(subtitle)}</span>{arrow}</h3>
            </a>
            <p>{escape(text)}</p>
            <div class="project-footer"><span>{devices}</span>{f"<div>{links}</div>" if links else ""}</div>
          </article>'''
    return out


def menu(lang, path, to=None):
    """The same page in the other languages; `to` gives the address where it is not the same path."""
    item = lambda l: (f'<li><a href="{to(l) if to else link(l, path)}" lang="{l}" hreflang="{l}"{" aria-current=" + chr(34) + "page" + chr(34) if l == lang else ""}>'
                      f'<bdi>{WORDS[l]["language"]}</bdi></a></li>')
    items, name = ''.join(map(item, LANGS if path else MAIN)), WORDS[lang]['language']
    if not path:
        items += '<li class="rule" aria-hidden="true"></li>' + ''.join(map(item, REST))
    return (f'<details class="langs"><summary aria-label="{WORDS[lang]["choose"]}: {name}">{name}</summary>'
            f'<ul{"" if path else " class=" + chr(34) + "many" + chr(34)}>{items}</ul></details>')


def is_english(lang):
    return LIKE.get(lang, lang) == 'en'


def search(lang, path, languages):
    """What the head tells a search engine. `languages` have this page; British, Australian and Canadian English repeat the main one."""
    lines = [f'<link rel="canonical" href="{SITE}{link("en" if is_english(lang) else lang, path)}">']
    cluster = [l for l in INDEXED_LOCALES if l in languages]
    if lang not in cluster and not is_english(lang):
        lines.insert(0, '<meta name="robots" content="noindex">')
    if lang in cluster and len(cluster) > 1:
        lines += [f'<link rel="alternate" hreflang="{code}" href="{SITE}{link(l, path)}">' for code, l in [*zip(cluster, cluster), ('x-default', 'en')]]
    if lang in PAGE_LOCALES:
        lines.append(f'<link rel="alternate" type="application/rss+xml" title="{escape(WORDS[lang]["posts"])} — Denis Malin" href="{SITE}{link(lang, "posts/feed.xml")}">')
    return '\n  '.join(lines)


def fill(template, lang, path, **more):
    """Put {name} from `more` and {words[name]} from words/ into a template."""
    values = {'lang': lang, 'script': (' dir="rtl"' if lang in RTL else '') + (' class="upright"' if lang in UPRIGHT else ''),
              'home': link(lang), 'blog_lang': BLOG[lang], 'blog': link(BLOG[lang], 'posts/'), 'url': link(lang, path), 'menu': menu(lang, path),
              'search': search(lang, path, LANGS if path else HOMES), 'picture': picture_tags(), **more}
    return re.sub(r'\{words\[(\w+)\]\}|\{([\w./]+)\}', lambda m: WORDS[lang][m[1]] if m[1] else values[m[2]], template)


def picture(post):
    """The picture of a link to the post: a JPEG copy of the first photo, as not every messenger shows WebP."""
    return f'{SITE}/posts/share/{Path(covered(post)[0]["file"]).stem}.jpg' if post.get('photos') else SITE + SHARE


def picture_tags(post=None):
    """A large card for a link to a page; without a post, with the picture of the site."""
    w, h = (covered(post)[0][k] for k in 'wh') if post and post.get('photos') else (1200, 630)
    return (f'<meta property="og:image" content="{picture(post or {})}">\n  <meta property="og:image:width" content="{w}">\n'
            f'  <meta property="og:image:height" content="{h}">\n  <meta name="twitter:card" content="summary_large_image">')


def share_photos(posts, root):
    """Make the copies that are missing, remove those that no page needs."""
    folder = root / 'posts/share'
    wanted = {folder / picture(p).rsplit('/', 1)[1]: covered(p)[0]['file'] for p in posts if p.get('page') and p.get('photos')}
    folder.mkdir(exist_ok=True)
    for old in set(folder.glob('*.jpg')) - set(wanted):
        old.unlink()
    for path, photo in wanted.items():
        if not path.exists():
            subprocess.run(['magick', root / 'posts/photos' / photo, '-strip', '-quality', '88', path], check=True)


def schema(post, lang):
    url = SITE + permalink(post, [], lang)
    data = {'@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': title(post, lang), 'datePublished': post['date'], 'inLanguage': lang,
            'url': url, 'mainEntityOfPage': url, 'image': picture(post), 'author': {'@type': 'Person', '@id': PERSON, 'name': 'Denis Malin', 'url': SITE + '/'}}
    return json_ld(data)


def json_ld(data):
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace('</', '<\\/') + '</script>'


def about_site(lang):
    """Who makes the site, for search engines; the profiles are those in the contacts of home.html."""
    return json_ld({'@context': 'https://schema.org', '@graph': [
        {'@type': 'Person', '@id': PERSON, 'name': 'Denis Malin', 'alternateName': 'skar404', 'url': SITE + '/', 'image': SITE + '/img/denis-climbing.jpg', 'sameAs': PROFILES},
        {'@type': 'WebSite', '@id': SITE + '/#website', 'name': 'malina.page', 'url': SITE + '/', 'inLanguage': lang, 'author': {'@id': PERSON}}]})


def beside(post, posts, lang):
    """The posts with pages before and after this one, and its place in the archive."""
    words, pages = PAGE_WORDS[lang], [p for p in posts if p.get('page')]
    at = pages.index(post)
    item = lambda p, name: (f'<a class="{name}" href="{permalink(p, posts, lang)}"><span>{words[name]}</span> {escape(title(p, lang))}</a>')
    return (f'<nav class="beside" aria-label="{words["beside"]}">' + (item(pages[at + 1], 'earlier') if at + 1 < len(pages) else '')
            + (item(pages[at - 1], 'newer') if at else '') + f'<a class="archive" href="{address(post, posts, lang)}">{WORDS[lang]["all_posts"]}</a></nav>')


def about_years(posts, years, front, lang):
    """The description of an archive page: the titles of its long posts."""
    if lang not in PAGE_LOCALES or years == front:
        return escape(WORDS[lang]['blog_description'])
    words = PAGE_WORDS[lang]
    these = [p for p in posts if p['date'][:4] in years]
    names = [words['quote'].format(title(p, lang)) for p in these if p.get('page')][:3]
    rest = len(these) - len(names)
    return escape(words['year'].format(year=years[0]) + (', '.join(names) + (words['and'].format(n=rest) if rest else '.') if names else words['all'].format(n=rest)))


def rss(posts, lang):
    """The newest posts, long and short."""
    words, home, x = WORDS[lang], SITE + link(lang, 'posts/'), lambda text: escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text))
    items = ''
    for p in posts[:FEED]:
        when = format_datetime(datetime.fromisoformat(p['date']).replace(tzinfo=timezone.utc))
        text = summary(p, lang) if p['text'].get(lang) else ''
        items += (f'\n  <item>\n   <title>{x(excerpt(p, lang))}</title>\n   <link>{SITE}{permalink(p, posts, lang)}</link>\n'
                  f'   <guid isPermaLink="false">malina.page/{lang}/post-{p["id"]}</guid>\n   <pubDate>{when}</pubDate>\n'
                  + (f'   <description>{x(text)}</description>\n' if text else '') + '  </item>')
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n <channel>\n'
            f'  <title>{x(words["posts"])} — Denis Malin</title>\n  <link>{home}</link>\n  <description>{x(words["blog_description"])}</description>\n'
            f'  <language>{lang}</language>\n  <atom:link href="{home}feed.xml" rel="self" type="application/rss+xml"/>{items}\n </channel>\n</rss>\n')


def sitemaps(posts, older):
    """sitemap.xml lists the others: pages and posts of each language. hreflang is in HTML only."""
    head, ns = '<?xml version="1.0" encoding="UTF-8"?>\n', ' xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    lists = {f'sitemap-{l}.xml': [link(l), *(f'/{p}' for p in ENGLISH_ONLY if l == 'en')] for l in INDEXED_LOCALES}
    for l in INDEXED_LOCALES:
        if l in LANGS:
            lists[f'sitemap-posts-{l}.xml'] = [link(l, f'posts/{y}') for y in ['', *(y + '/' for y in older)]] + [permalink(p, posts, l) for p in posts if page_of(p, l)]
    out = {name: f'{head}<urlset{ns}' + ''.join(f'  <url><loc>{SITE}{p}</loc></url>\n' for p in pages) + '</urlset>\n' for name, pages in lists.items()}
    return {'sitemap.xml': f'{head}<sitemapindex{ns}' + ''.join(f'  <sitemap><loc>{SITE}/{name}</loc></sitemap>\n' for name in lists) + '</sitemapindex>\n', **out}


OURS = re.compile(r'(<a href="https://(?:slowth\.app|arrivals\.day|raylio\.app|malina\.page))/?((?:support\.html)?")')


def same_language(html, lang):
    """Lead the links to our other sites, which are in the same languages, to the language of the page."""
    return html if lang == 'en' else OURS.sub(lambda m: f'{m[1]}/{lang}/{m[2]}', html)


def version(path):
    return hashlib.md5(path.read_bytes()).hexdigest()[:10]


def save_posts(posts):
    draft = HERE / 'posts.tmp'
    draft.write_text(json.dumps(posts, ensure_ascii=False, indent=1) + '\n')
    draft.replace(HERE / 'posts.json')


def build(root=ROOT):
    posts = json.loads((HERE / 'posts.json').read_text())
    posts.sort(key=lambda p: (p['date'], p['id']), reverse=True)
    SETTINGS.update(DEFAULTS, **json.loads((HERE / 'settings.json').read_text()))
    home, page, single, viewer, lost = ((HERE / name).read_text() for name in ('home.html', 'page.html', 'post.html', 'viewer.html', '404.html'))
    for p in settle(posts):
        print(f'post {p["id"]}: a page of its own, /posts/{p["page"]["slug"]}/, "{p["page"]["title"]["en"]}". Check the address and the title in posts.json before publishing')
        save_posts(posts)
    check_pages(posts)
    ids = {p['id'] for p in posts}
    for p in posts:
        if p.get('reply') not in ids:
            p.pop('reply', None)
    files = {name: version(root / name) for name in ('studio.css', 'style.css', 'posts/style.css', 'posts/posts.js')}
    names = ', '.join(p['name'] for p in json.loads((HERE / 'projects.json').read_text()))
    front = recent(posts)
    older = sorted({p['date'][:4] for p in posts} - set(front), reverse=True)

    def write(lang, path, html):
        folder = root / link(lang, path).strip('/')
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'index.html').write_text(same_language(html, lang))

    for lang in HOMES:
        words = WORDS[lang]
        description = words['description'].format(names=names) if 'description' in words else f'Denis Malin. {words["intro"]}'
        write(lang, '', fill(home, lang, '', **files, person=about_site(lang), description=description, posts=preview(posts, lang),
                             released=projects(lang, False), soon=projects(lang, True)))
    for lang in LANGS:
        words = WORDS[lang]
        for years in [front, *([y] for y in older)]:
            path = '' if years == front else f'{years[0]}/'
            write(lang, 'posts/' + path, fill(
                page, lang, 'posts/' + path, **files, viewer=fill(viewer, lang, '', stack=STACK), phone=str(SETTINGS['phone']), front=' '.join(front),
                description=about_years(posts, years, front, lang),
                title=words['posts'] + (f', {years[0]}' if path else ''), years=years_nav(posts, years, lang),
                more=more(posts, years, lang), posts=blog(posts, years, lang)))
        for old in (root / link(lang, 'posts').strip('/')).glob('20[0-9][0-9]/index.html'):
            if old.parent.name not in older:
                old.unlink()
    own = [p for p in posts if p.get('page')]
    share_photos(posts, root)
    for lang in PAGE_LOCALES:
        credit = '' if lang == 'ru' else (f'<p class="translation"><span>{WORDS[lang]["machine"]}</span> <a href="{{}}" hreflang="ru">{WORDS[lang]["original"]}</a></p>')
        for post in own:
            path = f'posts/{post["page"]["slug"]}/'
            write(lang, path, fill(
                single, lang, path, **files, viewer=fill(viewer, lang, '', stack=STACK), phone=str(SETTINGS['phone']), front=' '.join(front),
                menu=menu(lang, path, lambda l: permalink(post, posts, l)), search=search(lang, path, PAGE_LOCALES), title=escape(title(post, lang)),
                description=escape(summary(post, lang)), picture=picture_tags(post),
                date=post['date'], schema=schema(post, lang), kind=kind(post), credit=credit.format(permalink(post, posts, 'ru')),
                post=article(post, posts, None, None, False, lang, True), beside=beside(post, posts, lang)))
        for old in (root / link(lang, 'posts').strip('/')).glob('*/index.html'):
            if 'from _blog/post.html' in old.read_text() and old.parent.name not in {p['page']['slug'] for p in own}:
                old.unlink()
                old.parent.rmdir()
        (root / link(lang, 'posts/feed.xml').strip('/')).write_text(rss(posts, lang))
    # GitHub Pages has one 404 page for the whole site; it takes the language from the address.
    keys = 'lost_title', 'lost', 'lost_why', 'home', 'projects', 'posts', 'connect', 'photo'
    data = json.dumps({l: {**{k: WORDS[l][k] for k in keys}, 'rtl': l in RTL, 'upright': l in UPRIGHT, 'blog': BLOG[l]} for l in HOMES if l != 'en'}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    (root / '404.html').write_text(fill(lost, 'en', '', **files, data=data))
    maps = sitemaps(posts, older)
    for old in root.glob('sitemap-*.xml'):
        if old.name not in maps:
            old.unlink()
    for name, text in maps.items():
        (root / name).write_text(text)
    print(f'{len(posts)} posts, {len(own)} with pages, {len(HOMES)} homepages, 404.html, {len(LANGS)} blogs: posts/' + ''.join(f', posts/{y}/' for y in older))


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
    print(f'Post {number} added in Russian. To translate it, add the other languages next to "ru" in _blog/posts.json and run build.')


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
