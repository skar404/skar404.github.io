#!/usr/bin/env python3
"""The homepage, the blog at /posts/ and the 404 page of malina.page, in every language of words/.

  python3 _blog/blog.py add 1350   take one post from the Telegram channel, then build
  python3 _blog/blog.py show 1336 8   show 8 frames of that post in the feed, then build
  python3 _blog/blog.py build      rebuild the pages after editing posts.json
  python3 _blog/edit.py            choose the frames of every post in the browser

English pages stand at the root, the others under their code: /de/, /de/posts/2024/. words/de.json holds the words of the
interface; a new file there adds a language. A file without the words of the blog (such as "months") adds only the homepage
and the 404 page; their links to the posts lead to the English blog. projects.json holds the names, icons and links of the projects, once for all languages.
Pages are made from home.html, page.html and 404.html.

Posts live in posts.json, newest first. Text is plain: a blank line starts a paragraph,
**bold**, ~~struck~~, `code`, ``` on its own line around a block of code, ### before a heading
and [name](https://…) are the only markup. `![3-5,8] caption` as a paragraph of its own puts these frames
between the paragraphs; the others open with the series. A post without a translation is shown in Russian. `title`, in the same languages as `text`, puts a heading above the post;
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
NO_HREFLANG = 'fil', 'pcm', 'yue'   # search engines take only two-letter codes there
UPRIGHT = *RTL, *'ja zh-Hans zh-Hant yue ko hy ka bn hi mr ne gu pa or ta te kn ml th'.split()   # no italics, no tight setting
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


def prose(post, lang):
    out = [f'<h3 class="lead">{escape(title(post, lang))}</h3>'] if post.get('title') else []
    for i, p in enumerate(paragraphs(text_of(post, lang))):
        code, frames = BLOCK.fullmatch(p), FRAMES.fullmatch(p)
        if code:
            out.append(f'<pre><code>{escape(code[1].strip(chr(10)))}</code></pre>')
            continue
        if frames:
            out.append(figure(post, frames[1], frames[2], lang))
            continue
        if p.startswith('### '):
            out.append(f'<h4>{inline(p[4:])}</h4>')
            continue
        kind = ('lead' if i == 0 and has_lead(post) else 'foot' if p.startswith('*') and not p.startswith('**')
                else 'aside' if re.match(r'p\.\s?[sd]\.|> ', p, re.I) else '')
        p = p[2:] if p.startswith('> ') and kind == 'aside' else p
        out.append(f'<p{f" class={chr(34)}{kind}{chr(34)}" if kind else ""}>{inline(p)}</p>')
    return '\n'.join(out)


def day(date, lang):
    y, m, d = map(int, date.split('-'))
    words = WORDS[lang]
    return words['date'].format(y=y, n=m, d=d, m=words['months'][m - 1] if words['months'] else m)


def stamp(date, lang):
    return f'<time datetime="{date}">{day(date, lang)}</time>'


def excerpt(post, lang):
    if post.get('title'):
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


def img(post, p, lang):
    return (f'<img data-frame="{p["n"]}" loading="lazy" width="{p["w"]}" height="{p["h"]}" src="/posts/photos/{escape(p["file"])}" '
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
    name = f'<div class="place"{original(post, lang)}>{inline(text_of(post, lang))}</div>' if kind(post) == 'album' and post['text']['ru'] else ''
    count, rest = series(post, {p['n'] for row in layout for p in row}, lang)
    return (f'<div class="gallery {place}-album" style="--sum:{least:.4f}">{rows(layout, lambda p: button(post, p, lang))}'
            f'<div class="caption">{name}{count}</div>{rest}</div>')


def title(post, lang):
    words = post.get('title') or post.get('name')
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


def reference(post, posts, lang):
    target = next((p for p in posts if p['id'] == post.get('reply')), None)
    if not target:
        return ''
    return (f'<a class="reference" href="{address(target, posts, lang)}"><span>↳ {WORDS[lang]["reply"]} {stamp(target["date"], lang)}</span>'
            f'<span class="excerpt"{original(target, lang)}>{escape(excerpt(target, lang))}</span></a>')


def article(post, posts, before, after, flip, lang):
    k, i, photos = kind(post), post['id'], post.get('photos', [])
    date = f'<a class="source" id="date-{i}" href="#post-{i}">{stamp(post["date"], lang)}</a>'
    text = '' if k == 'album' else f'<div class="prose"{original(post, lang)}>{prose(post, lang)}</div>'
    ref = reference(post, posts, lang)
    long = len(post['text']['ru']) > LONG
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
    return f'<article class="{cls}" id="post-{i}" aria-labelledby="date-{i}"{data}>\n{body}\n</article>'


def feed(posts, everything=None, lang='en'):
    kinds = [kind(p) for p in posts]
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
        if note.get('title'):
            opening, body = title(note, lang), [first, *more]
        else:
            opening, body = (first, more) if has_lead(note) else (excerpt(note, lang), [first])
        body = body[:3] if body and len(body[0]) < 160 else body[:1]
        text = ''.join(f'\n            <p>{escape(plain(p))}</p>' for p in body)
        out += f'''
          <article class="note" aria-labelledby="opening-{note["id"]}">
            <div class="byline"><time datetime="{note["date"]}">{day(note["date"], lang)}</time>{machine}</div>
            <h3 class="opening" id="opening-{note["id"]}">{escape(plain(opening))}</h3>{text}
            <a class="read" href="{address(note, posts, lang)}"><span>{words["read"]}</span><svg width="19" height="16" viewBox="0 0 19 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M0 8h17m-6-6 6 6-6 6"/></svg></a>
          </article>'''
    if album:
        ph = covered(album)
        images = rows(split(ph[:HOME], 2.2, 4), lambda p: (
            f'<img src="/posts/photos/{escape(p["file"])}" width="{p["w"]}" height="{p["h"]}" style="--r:{ratio(p):.4f}" '
            f'alt="{escape(alt(album, p, lang))}">'))
        out += f'''
          <a class="album" href="{address(album, posts, lang)}" aria-labelledby="caption-{album["id"]}">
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
              <div class="art" aria-hidden="true"><img src="{escape(p["icon"])}" alt="" width="{p["size"]}" height="{p["size"]}"></div>
              <h3>{escape(p["name"])}<span class="subtitle"><span class="sr-only">: </span>{escape(subtitle)}</span>{arrow}</h3>
            </a>
            <p>{escape(text)}</p>
            <div class="project-footer"><span>{devices}</span>{f"<div>{links}</div>" if links else ""}</div>
          </article>'''
    return out


def menu(lang, path):
    """The same page in the other languages."""
    item = lambda l: (f'<li><a href="{link(l, path)}" lang="{l}" hreflang="{l}"{" aria-current=" + chr(34) + "page" + chr(34) if l == lang else ""}>'
                      f'<bdi>{WORDS[l]["language"]}</bdi></a></li>')
    items, name = ''.join(map(item, LANGS if path else MAIN)), WORDS[lang]['language']
    if not path:
        items += '<li class="rule" aria-hidden="true"></li>' + ''.join(map(item, REST))
    return (f'<details class="langs"><summary aria-label="{WORDS[lang]["choose"]}: {name}">{name}</summary>'
            f'<ul{"" if path else " class=" + chr(34) + "many" + chr(34)}>{items}</ul></details>')


def alternates(path):
    return '\n  '.join(f'<link rel="alternate" hreflang="{code}" href="https://malina.page{link(l, path)}">'
                       for code, l in [*((l, l) for l in (LANGS if path else HOMES) if l not in NO_HREFLANG), ('x-default', 'en')])


def fill(template, lang, path, **more):
    """Put {name} from `more` and {words[name]} from words/ into a template."""
    values = {'lang': lang, 'script': (' dir="rtl"' if lang in RTL else '') + (' class="upright"' if lang in UPRIGHT else ''),
              'no_blog': str(lang not in LANGS).lower(), 'home': link(lang), 'blog_lang': BLOG[lang], 'blog': link(BLOG[lang], 'posts/'), 'url': link(lang, path), 'menu': menu(lang, path), 'alternates': alternates(path), **more}
    return re.sub(r'\{words\[(\w+)\]\}|\{([\w./]+)\}', lambda m: WORDS[lang][m[1]] if m[1] else values[m[2]], template)


def between(text, name, value):
    """Replace what stands between <!-- name --> and <!-- /name -->."""
    new, n = re.subn(rf'(<!-- {name} -->).*?(<!-- /{name} -->)', lambda m: m[1] + value + m[2], text, flags=re.S)
    if n != 1:
        sys.exit(f'expected one pair of {name} markers, found {n}')
    return new


OURS = re.compile(r'(<a href="https://(?:slowth\.app|arrivals\.day|raylio\.app|malina\.page))/?((?:support\.html)?")')


def same_language(html, lang):
    """Lead the links to our other sites, which are in the same languages, to the language of the page."""
    return html if lang == 'en' else OURS.sub(lambda m: f'{m[1]}/{lang}/{m[2]}', html)


def version(path):
    return hashlib.md5(path.read_bytes()).hexdigest()[:10]


def build(root=ROOT):
    posts = json.loads((HERE / 'posts.json').read_text())
    posts.sort(key=lambda p: (p['date'], p['id']), reverse=True)
    SETTINGS.update(DEFAULTS, **json.loads((HERE / 'settings.json').read_text()))
    home, page, lost = ((HERE / name).read_text() for name in ('home.html', 'page.html', '404.html'))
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
        write(lang, '', fill(home, lang, '', **files, description=description, posts=preview(posts, lang),
                             released=projects(lang, False), soon=projects(lang, True)))
    for lang in LANGS:
        words = WORDS[lang]
        for years in [front, *([y] for y in older)]:
            path = '' if years == front else f'{years[0]}/'
            write(lang, 'posts/' + path, fill(
                page, lang, 'posts/' + path, **files, stack=STACK, phone=str(SETTINGS['phone']), front=' '.join(front),
                title=words['posts'] + (f', {years[0]}' if path else ''), years=years_nav(posts, years, lang),
                more=more(posts, years, lang), posts=blog(posts, years, lang)))
        for old in (root / link(lang, 'posts').strip('/')).glob('20[0-9][0-9]/index.html'):
            if old.parent.name not in older:
                old.unlink()
    # GitHub Pages has one 404 page for the whole site; it takes the language from the address.
    keys = 'lost_title', 'lost', 'lost_why', 'home', 'projects', 'posts', 'connect', 'photo'
    data = json.dumps({l: {**{k: WORDS[l][k] for k in keys}, 'rtl': l in RTL, 'upright': l in UPRIGHT, 'blog': BLOG[l]} for l in HOMES if l != 'en'}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    (root / '404.html').write_text(fill(lost, 'en', '', **files, data=data))
    sitemap = root / 'sitemap.xml'
    pages = [link(l) for l in HOMES if l != 'en'] + [link(l, f'posts/{y}') for l in LANGS for y in ['', *(y + '/' for y in older)]]
    sitemap.write_text(between(sitemap.read_text(), 'posts', ''.join(f'\n  <url><loc>https://malina.page{p}</loc></url>' for p in pages) + '\n  '))
    print(f'{len(posts)} posts, {len(HOMES)} homepages, 404.html, {len(LANGS)} blogs: posts/' + ''.join(f', posts/{y}/' for y in older))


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
