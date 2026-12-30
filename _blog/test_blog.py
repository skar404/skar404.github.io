"""python3 _blog/test_blog.py"""
import json
import random
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import blog
import check_seo
import edit

POSTS = json.loads((blog.HERE / 'posts.json').read_text())


class Blog(unittest.TestCase):
    def setUp(self):
        blog.SETTINGS.update(blog.DEFAULTS)

    def test_any_order_keeps_every_post_and_photo_once(self):
        for seed in range(40):
            posts = random.Random(seed).sample(POSTS, len(POSTS))
            html = blog.feed(posts, lang='de')   # the English archive shows only the beginning of a long post
            self.assertEqual(re.findall(r'<article [^>]*id="post-(\d+)"', html), [str(p['id']) for p in posts])
            shown = re.findall(r'src="/posts/photos/([^"]+)"', html)
            self.assertEqual(sorted(shown), sorted(f['file'] for p in POSTS for f in p.get('photos', [])))
            # A text sits beside an album only when the album is the next post.
            kinds = [blog.kind(p) for p in posts]
            for post, k, after in zip(posts, kinds, kinds[1:] + [None]):
                if k in ('essay', 'brief'):
                    self.assertEqual(f'class="{k} alone" id="post-{post["id"]}"' in html, after != 'album')

    def test_text_is_escaped_and_only_http_becomes_a_link(self):
        out = blog.inline('<script>x</script> [a](javascript:alert(1)) [b"](https://e.com/?a=1&b="onclick=x) **<i>** https://ok.com/x.')
        self.assertEqual(set(re.findall(r'<(\w+)', out)), {'a', 'strong'})
        self.assertNotIn('href="javascript', out)
        self.assertNotRegex(out, r'<a [^>]*onclick="')
        self.assertIn('<a href="https://ok.com/x">https://ok.com/x</a>.', out)
        evil = {'id': 1, 'date': '2026-01-01', 'text': {'ru': '"><img src=x onerror=y>'},
                'photos': [{'file': 'a.webp', 'w': 3, 'h': 2, 'alt': {'ru': '"><b>'}}, {'file': 'b.webp', 'w': 3, 'h': 2}]}
        for html in (blog.feed([evil]), blog.preview([{**evil, 'text': {'ru': 'x', 'en': '"><img src=x onerror=y>'}}])):
            self.assertNotIn('<img src=x', html)
            self.assertNotIn('"><b>', html)

    def test_no_posts_no_block(self):
        self.assertEqual(blog.preview([]), '')
        self.assertEqual(blog.blog([], []), '')

    def test_untranslated_post_is_shown_in_russian_and_kept_off_the_homepage(self):
        post = {'id': 9, 'date': '2027-01-02', 'text': {'ru': 'Привет'}}
        self.assertIn('<div class="prose" lang="ru"><p class="lead">Привет</p></div>', blog.feed([post]))
        self.assertIn('<div class="prose"><p class="lead">Привет</p></div>', blog.feed([post], lang='ru'))
        self.assertNotIn('Привет', blog.preview([post, *POSTS]))

    def test_any_number_of_frames(self):
        for album in (p for p in POSTS if len(p.get('photos', [])) > 1):
            album = {k: v for k, v in album.items() if k != 'rows'}
            total = len(album['photos'])
            for place in blog.PLACES:
                for n in range(1, total + 1):
                    html = blog.gallery({**album, 'show': n}, place)
                    self.assertEqual(html.count('class="frame"'), n)
                    self.assertEqual(html.count('<img'), total)
                    if n > 3:   # no row is a thin strip or a lone portrait
                        for part in re.findall(r'class="part" style="--r:([\d.]+)', html):
                            self.assertTrue(.6 < float(part) < 4.6, (album['id'], place, n, part))

    def test_frames_in_the_feed_are_large(self):
        photos = lambda *r: [{'file': f'{i}.webp', 'w': w, 'h': 100} for i, w in enumerate(r)]
        for place, shape, want in (('story', (67,) * 5, [3]), ('story', (67, 150, 150, 67, 150, 67), [2, 2]), ('story', (133,) * 9, [2, 2]),
                                   ('full', (67,) * 10, [5]), ('full', (67, 150, 150, 67, 150, 67), [3, 3]), ('story', (67, 67), [2])):
            self.assertEqual([len(row) for row in blog.large(photos(*shape), place)], want, (place, shape))

    def test_larger_copies_are_offered_only_where_they_are(self):
        photo = {'file': 'a.webp', 'w': 533, 'h': 800, 'n': 1}
        self.assertNotIn('srcset', blog.img(POSTS[0], photo, 'en'))
        html = blog.img(POSTS[0], {**photo, 'large': [1200, 2000]}, 'en')
        self.assertIn(' data-srcset="/posts/photos/a.webp 533w, /posts/photos/a-1200.webp 800w, /posts/photos/a-2000.webp 1332w"', html)
        self.assertIn(' src="/posts/photos/a.webp"', html)
        folder = blog.ROOT / 'posts/photos'
        named = {name for p in POSTS for f in p.get('photos', []) for name in [f['file'], *(f['file'].replace('.webp', f'-{side}.webp') for side in f.get('large', []))]}
        self.assertEqual({f.name for f in folder.glob('*.webp')}, named)

    def test_rows_and_settings(self):
        photos = [{'file': f'{i}.webp', 'w': 67, 'h': 100} for i in range(8)]
        post = {'id': 9, 'date': '2027-01-02', 'text': {'ru': ''}, 'photos': photos}
        html = blog.gallery({**post, 'rows': [1, 3], 'cover': [5]}, 'full')
        self.assertEqual([row.count('class="frame"') for row in html.split('class="row"')[1:]], [1, 3])
        self.assertEqual(re.findall(r'data-frame="(\d)', html), list('51234678'))
        blog.SETTINGS.update(frames=3)
        self.assertEqual(blog.gallery(post, 'full').count('class="frame"'), 3)
        blog.SETTINGS.update(frames=8, size=.6)
        self.assertGreater(blog.gallery(post, 'full').count('class="frame"'), 5)

    def test_editor_accepts_only_frames_of_the_post(self):
        posts = [{'id': 9, 'photos': [{}] * 5, 'show': 2}]
        edit.change(posts, {'id': 9, 'cover': [3, 1], 'rows': [1, 1]})
        self.assertEqual(posts[0], {'id': 9, 'photos': [{}] * 5, 'cover': [3, 1], 'rows': [1, 1]})
        edit.change(posts, {'id': 9})
        self.assertEqual(posts[0], {'id': 9, 'photos': [{}] * 5})
        for bad in ({'id': 8}, {'id': 9, 'show': 6}, {'id': 9, 'show': 0}, {'id': 9, 'show': True}, {'id': 9, 'rows': [3, 3]}, {'id': 9, 'rows': []},
                    {'id': 9, 'cover': [1, 1]}, {'id': 9, 'cover': [6]}, {'id': 9, 'cover': 'x'}, {'id': 9, 'text': 'x'}):
            with self.assertRaises(ValueError, msg=bad):
                edit.change(posts, bad)
        self.assertEqual(edit.settings({'frames': 4, 'size': 1.2, 'phone': 1, 'page_words': 100}), {'frames': 4, 'size': 1.2, 'phone': 1, 'page_words': 100})
        for bad in ({}, {'frames': 0, 'size': 1, 'phone': 1, 'page_words': 100}, {'frames': 4, 'size': 9, 'phone': 1, 'page_words': 100}, {'frames': 4, 'size': 1, 'phone': '1', 'page_words': 100}):
            with self.assertRaises(ValueError, msg=bad):
                edit.settings(bad)

    def test_title_heads_the_post_everywhere(self):
        post = {'id': 9, 'date': '2027-01-02', 'title': {'ru': 'Имя', 'en': 'A <b>'}, 'text': {'ru': 'Привет', 'en': 'Hello'}}
        html = blog.feed([post, {'id': 10, 'date': '2027-01-03', 'reply': 9, 'text': {'ru': 'Да'}}])
        self.assertIn('<h3 class="lead">A &lt;b&gt;</h3>\n<p>Hello</p>', html)
        self.assertIn('<h3 class="lead">Имя</h3>\n<p>Привет</p>', blog.feed([post], lang='ru'))
        self.assertIn('excerpt">A &lt;b&gt;<', html)
        self.assertNotIn('<h3', blog.feed([{**next(p for p in POSTS if not p.get('title')), 'name': {'ru': 'Имя'}}]))
        self.assertRegex(blog.preview([post]), r'<h3 [^>]*>A &lt;b&gt;</h3>\s*<p>Hello</p>')

    def test_a_long_post_gets_a_page_by_itself(self):
        long = {'id': 9, 'date': '2027-01-02', 'text': {'ru': 'Привет, мир. ' + 'слово ' * 99, 'en': 'Hello, Nausicaä’s world. ' + 'word ' * 99}}
        posts = [long, {'id': 8, 'date': '2027-01-01', 'text': {'ru': 'слово ' * 99, 'en': 'x'}}, {**long, 'id': 7, 'page': False}, {**long, 'id': 6},
                 {'id': 5, 'date': '2027-01-01', 'text': {'ru': 'слово ' * 200}}]
        self.assertEqual([p['id'] for p in blog.settle(posts)], [9, 6])
        self.assertEqual(long['page'], {'slug': 'hello-nausicaas-world', 'title': {'en': 'Hello, Nausicaä’s world', 'ru': 'Привет, мир'}})
        self.assertEqual(posts[3]['page']['slug'], 'hello-nausicaas-world-2')
        self.assertEqual(blog.settle(posts), [])
        blog.check_pages(posts)
        for bad in ({'slug': '2024', 'title': long['page']['title']}, {'slug': 'A b', 'title': long['page']['title']}, {'slug': 'photos', 'title': long['page']['title']}, {'slug': 'x', 'title': {'en': 'x'}}, True):
            with self.assertRaises(ValueError, msg=bad):
                blog.check_pages([{**long, 'page': bad}])
        with self.assertRaises(ValueError):
            blog.check_pages([long, {**long, 'id': 1}])

    def test_the_archive_shows_the_beginning_and_the_page_everything(self):
        post = {'id': 9, 'date': '2027-01-02', 'page': {'slug': 'x-y', 'title': {'ru': 'Имя', 'en': 'A <b>'}}, 'photos': [{'file': 'a.webp', 'w': 3, 'h': 2}] * 2,
                'text': {l: '**Name**\n\nOne\n\nTwo' for l in ('ru', 'en', 'de')}}
        html = blog.feed([post])
        self.assertIn('id="post-9"', html)
        self.assertEqual(blog.picture(post), 'https://malina.page/posts/share/a.jpg')
        self.assertIn('width" content="3"', blog.picture_tags(post))
        self.assertIn('https://malina.page/img/og.jpg"', blog.picture_tags({'id': 1}))
        self.assertIn('<h3 class="lead"><a href="/posts/x-y/">A &lt;b&gt;</a></h3>\n<p>One</p>\n<p><a class="full" href="/posts/x-y/"', html)
        self.assertNotIn('Two', html)
        self.assertNotIn('a.webp', html)
        whole = blog.article(post, [post], None, None, False, 'ru', True)
        self.assertRegex(whole, r'(?s)<p>One</p>\n<p>Two</p>.*a\.webp')
        self.assertNotIn('Name', whole)
        self.assertRegex(blog.feed([post], lang='de'), r'(?s)a\.webp.*Name.*Two')
        self.assertIn('/posts/x-y/', blog.preview([post]))
        self.assertIn('/de/posts/#post-9', blog.preview([post], 'de'))
        self.assertEqual(blog.summary(post, 'en'), 'One. Two.')
        post['text']['en'] = 'You need:\n- a visa\n- a ticket'
        self.assertEqual(blog.summary(post, 'en'), 'You need: a visa, a ticket.')

    def test_a_post_with_a_page_can_be_whole_or_have_frames_in_the_archive(self):
        page = {'slug': 'x-y', 'title': {'ru': 'Имя', 'en': 'A name'}}
        post = {'id': 9, 'date': '2027-01-02', 'photos': [{'file': f'{n}.webp', 'w': 3, 'h': 2} for n in range(1, 5)], 'text': {l: '**Name**\n\nOne\n\nTwo' + ' word' * 100 for l in ('ru', 'en')}}
        whole = blog.feed([{**post, 'page': {**page, 'open': True}}])
        self.assertRegex(whole, r'(?s)<a href="/posts/x-y/">A name</a></h3>\n<p>One</p>\n<p>Two word.*1\.webp')
        self.assertNotIn('class="full"', whole)
        some = blog.feed([{**post, 'page': {**page, 'preview': [1, 3]}}])
        self.assertIn('class="full"', some)
        self.assertNotIn('Two', some)
        shown, rest = some.split('<template>')
        self.assertEqual([re.findall(r'data-frame="(\d)"', part) for part in (shown, rest)], [['1', '3'], ['2', '4']])
        self.assertIn('4 photos', some)
        for bad in ({'open': False}, {'open': 1}, {'preview': []}, {'preview': [5]}, {'preview': True}, {'other': 1}):
            with self.assertRaises(ValueError, msg=bad):
                blog.check_pages([{**post, 'page': {**page, **bad}}])
        posts = [{**post, 'page': {**page, 'open': True, 'preview': [1]}}]
        edit.change_page(posts, {'id': 9, 'page': {**page, 'slug': 'new'}})
        self.assertEqual(posts[0]['page'], {**page, 'slug': 'new', 'open': True, 'preview': [1]})

    def test_every_post_page_differs(self):
        own = [p for p in POSTS if p.get('page')]
        for lang in blog.PAGE_LOCALES:
            for of in (blog.title, blog.summary, lambda p, l: blog.permalink(p, POSTS, l)):
                self.assertEqual(len({of(p, lang) for p in own}), len(own))
            years = sorted({p['date'][:4] for p in POSTS})
            self.assertEqual(len({blog.about_years(POSTS, [y], ['x'], lang) for y in years}), len(years))
            items = ET.fromstring(blog.rss(POSTS, lang)).findall('channel/item')
            self.assertEqual(len(items), blog.FEED)
            self.assertTrue(all(i.find('title').text and i.find('link').text.startswith('https://malina.page' + blog.link(lang, 'posts/')) for i in items))

    def test_editor_of_pages(self):
        posts = [{'id': 9, 'text': {'ru': 'a', 'en': 'b'}}]
        edit.change_page(posts, {'id': 9, 'page': {'slug': '', 'title': {'ru': 'Имя', 'en': 'A name'}}})
        self.assertEqual(posts[0]['page']['slug'], 'a-name')
        for bad in ({'id': 9, 'page': {'slug': '2024', 'title': {'ru': 'x', 'en': 'x'}}}, {'id': 9, 'page': True}, {'id': 9, 'page': None}, {'id': 9}, {'id': 8, 'page': False}):
            with self.assertRaises(ValueError, msg=bad):
                edit.change_page(posts, bad)
        self.assertEqual(posts[0]['page']['slug'], 'a-name')
        edit.change_page(posts, {'id': 9, 'page': False})
        self.assertIs(posts[0]['page'], False)

    def test_code_is_kept_as_written(self):
        post = {'id': 9, 'date': '2027-01-02', 'text': {'ru': 'Вот\n\n```\nif a < b:\n\n  **x**\n```\n\n`y` ~~z~~'}}
        html = blog.feed([post])
        self.assertIn('<pre><code>if a &lt; b:\n\n  **x**</code></pre>', html)
        self.assertIn('<code>y</code> <s>z</s>', html)

    def test_older_years_have_their_own_pages(self):
        posts = [{'id': y, 'date': f'{y}-01-01', 'text': {'ru': 'x'}} for y in (2026, 2025, 2024)]
        self.assertEqual([blog.address(p, posts) for p in posts], ['/posts/#post-2026', '/posts/#post-2025', '/posts/2024/#post-2024'])
        self.assertEqual(blog.years_nav(posts, ['2024']), '<a href="/posts/#year-2026">2026</a><a href="/posts/#year-2025">2025</a><a href="/posts/2024/" aria-current="true">2024</a>'.replace('/posts/2024/', '#year-2024'))

    def test_each_page_leads_to_the_next_year(self):
        posts = [{'id': y, 'date': f'{y}-01-01', 'text': {'ru': 'x'}} for y in (2026, 2025, 2023, 2020)]
        self.assertIn('class="more" href="/posts/2023/" data-next>', blog.more(posts, ['2026', '2025']))
        self.assertIn('href="/posts/2020/"', blog.more(posts, ['2023']))
        self.assertEqual(blog.more(posts, ['2020']), '')

    def test_album_without_words(self):
        post = {'id': 9, 'date': '2027-01-02', 'text': {'ru': ''}, 'photos': [{'file': 'a.webp', 'w': 3, 'h': 2}] * 2}
        self.assertIn('2 photos', blog.feed([post]))

    def test_message_from_the_channel(self):
        m = blog.Message()
        m.feed('''<a class="tgme_widget_message_reply" href="https://t.me/c/7"><div class="js-message_reply_text">old</div></a>
          <a class="tgme_widget_message_photo_wrap" style="width:1px;background-image:url('https://x.y/1.jpg')"></a>
          <div class="tgme_widget_message_text js-message_text">Раз &lt;b&gt; <b>два</b><br/><br/><a href="https://a.b/">https://a.b</a>
          <a href="https://t.me/z">@z</a> <a href="tg://x">q</a> <i class="emoji"><b>🙂</b></i></div><time datetime="2026-12-14T16:19:37+00:00">''')
        self.assertEqual((m.reply, m.photos, m.date), ('7', ['https://x.y/1.jpg'], '2026-12-14'))
        self.assertEqual(blog.tidy(m.text), 'Раз <b> **два**\nhttps://a.b\n[@z](https://t.me/z) q 🙂')


class Languages(unittest.TestCase):
    BLOG = set('date months description machine original read photos about blog_description years jump top older reply close previous next all_photos'.split())

    def test_every_language_has_every_word_and_project(self):
        en = blog.WORDS['en']
        projects = {p['id'] for p in json.loads((blog.HERE / 'projects.json').read_text())}
        for lang, words in blog.WORDS.items():
            missing = set(en) - set(words)
            self.assertLessEqual(set(words), set(en), lang)
            self.assertEqual(missing, set() if blog.LIKE.get(lang, lang) in blog.LANGS else self.BLOG, lang)
            self.assertEqual(set(words['apps']), projects, lang)
            self.assertEqual([k for k in words if '{' in en[k] and k != 'date' and sorted(re.findall('{.*?}', en[k])) != sorted(re.findall('{.*?}', words[k]))], [], lang)

    def test_links_to_our_sites_lead_to_the_language_of_the_page(self):
        for url, to in (('https://slowth.app', 'https://slowth.app/de/'), ('https://arrivals.day/support.html', 'https://arrivals.day/de/support.html'),
                        ('https://malina.page/', 'https://malina.page/de/'), ('https://slowth.app.example/', None), ('https://slowth.app/de/', None)):
            self.assertEqual(blog.same_language(f'<a href="{url}">', 'de'), f'<a href="{to or url}">')
            self.assertEqual(blog.same_language(f'<a href="{url}">', 'en'), f'<a href="{url}">')

    def test_translations_keep_links_code_and_paragraphs(self):
        of = lambda text: (len(blog.paragraphs(text)), blog.BLOCK.findall(text)[1:], sorted(re.findall(r'!\[[\d,-]+\]', text)),
                           sorted({u.rstrip('.,') for u in re.findall(r'https?://[^\s()<>"`\u3000-\u303f\uff00-\uff60]+', text) if 'wikipedia.org' not in u}))
        for post in POSTS:
            if post['text']['ru']:
                self.assertEqual(set(post['text']), set(blog.LANGS), post['id'])
                for lang in blog.LANGS:
                    if lang not in ('ru', 'en'):
                        self.assertEqual(of(post['text'][lang]), of(post['text']['en']), (post['id'], lang))

    def test_links_stay_in_the_language(self):
        html = blog.blog(POSTS, blog.recent(POSTS), 'pt-BR') + blog.more(POSTS, ['2025'], 'pt-BR') + blog.preview(POSTS, 'pt-BR')
        inner = set(re.findall(r'href="(/[^"#]*)', html))
        self.assertEqual({h for h in inner if not h.startswith('/pt-BR/')}, {'/ru/posts/'})   # the original

    def test_the_list_of_languages_in_the_docs_is_the_one_of_the_site(self):
        text = (Path(__file__).parent.parent / '_docs/languages.md').read_text()
        core, rest = text.split('## The first group')[1].split('## Adding')[0].split('## The second group')
        rows = [re.findall(r'^\| `([^`]+)` \| ([^|]+) \|.*\|(.*)\|$', part, re.M) for part in (core, rest)]
        for langs, part in zip((blog.MAIN, blog.REST), rows):
            self.assertEqual([(l, blog.WORDS[l]['language'], l in blog.RTL, l in blog.LANGS) for l in langs], [(l, name, 'right to left' in note, 'blog' in note) for l, name, note in part])

    def test_a_language_without_a_blog_leads_to_the_english_one(self):
        self.assertEqual(blog.fill('<html lang="{lang}"{script}>{blog}', 'ar', ''), '<html lang="ar" dir="rtl" class="upright">/posts/')
        self.assertIn('href="/es/posts/"', blog.preview(POSTS, 'es-MX'))
        self.assertNotIn(blog.WORDS['en-GB']['in_english'], blog.projects('en-GB', False))
        html = blog.preview(POSTS, 'ar')
        self.assertIn(blog.WORDS['ar']['all_posts'], html)
        self.assertIn('lang="en" dir="ltr"', html)
        self.assertEqual({h.split('#')[0] for h in re.findall(r'href="([^"]*)', html)} - {blog.permalink(p, POSTS) for p in POSTS if p.get('page')}, {'/posts/'})
        self.assertEqual(blog.menu('ar', '').count('hreflang='), len(blog.HOMES))
        self.assertEqual(blog.menu('de', 'posts/').count('hreflang='), len(blog.LANGS))

    def test_search_engines_get_only_the_languages_of_the_list(self):
        self.assertIn('hreflang="x-default"', blog.search('ru', '', blog.HOMES))
        self.assertNotIn('hreflang="de"', blog.search('ru', '', blog.HOMES))
        self.assertTrue(blog.search('de', '', blog.HOMES).startswith('<meta name="robots" content="noindex">'))
        self.assertEqual(blog.search('en-GB', '', blog.HOMES), '<link rel="canonical" href="https://malina.page/">')

    def test_the_check_of_the_site_finds_each_fault(self):
        page = lambda lang, url, more='': (f'<html lang="{lang}"><head><link rel="canonical" href="https://a.b{url}">'
                                          + ''.join(f'<link rel="alternate" hreflang="{l}" href="https://a.b{u}">' for l, u in (('en', '/'), ('ru', '/ru/'), ('x-default', '/')))
                                          + '<title>T</title><meta name="description" content="D">' + more + '<h1 id="top">H</h1><a href="/ru/#top">x</a>')
        xml = lambda tag, item, urls: f'<{tag} xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<{item}><loc>https://a.b{u}</loc></{item}>' for u in urls) + f'</{tag}>'
        good = {'index.html': page('en', '/'), 'ru/index.html': page('ru', '/ru/'), 'robots.txt': 'Sitemap: https://a.b/sitemap.xml\n',
                'sitemap.xml': xml('sitemapindex', 'sitemap', ['/sitemap-en.xml']), 'sitemap-en.xml': xml('urlset', 'url', ['/', '/ru/'])}
        faults = {'is noindex|but noindex': {'ru/index.html': page('ru', '/ru/', '<meta name="robots" content="NOINDEX, follow">')},
                  'canonical is': {'ru/index.html': page('ru', '/')}, 'not mutual': {'ru/index.html': page('ru', '/ru/').replace('hreflang="en"', 'hreflang="x"')},
                  'there is no page': {'sitemap-en.xml': xml('urlset', 'url', ['/', '/ru/', '/de/'])}, 'mismatched tag|not well-formed': {'sitemap-en.xml': '<a><b></a>'},
                  'twice': {'sitemap-en.xml': xml('urlset', 'url', ['/', '/ru/', '/'])}, 'not an index': {'sitemap.xml': xml('urlset', 'url', ['/'])},
                  'robots.txt': {'robots.txt': 'User-agent: *\n'},
                  'without one h1': {'ru/index.html': page('ru', '/ru/', '<h1>Second</h1>')}, 'without a title': {'ru/index.html': page('ru', '/ru/').replace('<title>T', '<title> ')},
                  'without one description': {'ru/index.html': page('ru', '/ru/').replace('content="D"', 'content=""')},
                  'without a canonical': {'about.html': '<html lang="en"><title>T</title><meta name="description" content="D"><h1>H</h1>'},
                  'JSON-LD': {'ru/index.html': page('ru', '/ru/', '<script type="application/ld+json">{"a": }</script>')},
                  '/ru/: /gone.png is missing|/ru/index.html: /gone.png is missing': {'ru/index.html': page('ru', '/ru/', '<img src="/gone.png">')},
                  'gone.html is missing': {'ru/index.html': page('ru', '/ru/', '<a href="gone.html">x</a>')},
                  'og.jpg is missing': {'ru/index.html': page('ru', '/ru/', '<meta property="og:image" content="https://a.b/og.jpg">')},
                  'no such anchor': {'ru/index.html': page('ru', '/ru/', '<a href="/#gone">x</a>')},
                  'leads to index.html': {'ru/index.html': page('ru', '/ru/', '<a href="../index.html">x</a>')}}
        for expected, change in {None: {}, **faults}.items():
            with tempfile.TemporaryDirectory() as folder:
                for name, text in {**good, **change}.items():
                    (Path(folder) / name).parent.mkdir(exist_ok=True)
                    (Path(folder) / name).write_text(text)
                errors = check_seo.check(folder, 'https://a.b', ['en', 'ru'], no_index_links=True)[0]
                self.assertRegex('\n'.join(errors), expected) if expected else self.assertEqual(errors, [])

    def test_the_homepage_and_the_posts_name_one_person(self):
        data = lambda html: json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html)[1])
        person, site = data(blog.about_site('ru'))['@graph']
        self.assertEqual(site['author']['@id'], person['@id'])
        self.assertEqual(data(blog.schema(next(p for p in POSTS if p.get('page')), 'en'))['author']['@id'], person['@id'])
        home = (blog.HERE / 'home.html').read_text()
        self.assertTrue(all(f'href="{url}"' in home for url in person['sameAs']))

    def test_the_check_skips_files_behind_redirects(self):
        with tempfile.TemporaryDirectory() as folder:
            root, xml = Path(folder), '<{0} xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><{1}><loc>https://a.b{2}</loc></{1}></{0}>'
            (root / 'en').mkdir()
            (root / 'en/index.html').write_text('<html lang="en"><title>T</title><meta name="description" content="D"><link rel="canonical" href="https://a.b/en/"><h1>H</h1>')
            (root / 'privacy.html').write_text('<html lang="en"><link rel="canonical" href="https://a.b/gone/">')
            (root / 'robots.txt').write_text('Sitemap: https://a.b/sitemap.xml\n')
            (root / 'sitemap.xml').write_text(xml.format('sitemapindex', 'sitemap', '/sitemap-en.xml'))
            (root / 'sitemap-en.xml').write_text(xml.format('urlset', 'url', '/en/'))
            check = lambda *moving: '\n'.join(check_seo.check(root, 'https://a.b', ['en'], moving=moving)[0])
            self.assertIn('/gone/ is missing', check())
            self.assertEqual(check('/', '/privacy'), '')
            (root / 'sitemap-en.xml').write_text(xml.format('urlset', 'url', '/privacy'))
            self.assertIn('it redirects', check('/privacy'))

    def test_an_address_ends_at_chinese_punctuation(self):
        self.assertIn('<a href="https://a.b/">https://a.b/</a>（x）', blog.inline('https://a.b/（x）'))

    def test_dates(self):
        self.assertEqual([blog.day('2026-12-07', l) for l in ('en', 'ru', 'de', 'pt-BR', 'ja')],
                         ['7 Dec 2026', '7 дек. 2026', '7. Dez. 2026', '7 de dez. de 2026', '2026年12月7日'])

    def test_a_report_has_frames_between_paragraphs(self):
        photos = [{'file': f'{i}.webp', 'w': 4, 'h': 3} for i in range(1, 7)]
        html = blog.feed([{'id': 9, 'date': '2027-01-02', 'title': {'ru': 'И'}, 'photos': photos, 'text': {'ru': 'Раз\n\n![2-3,5] <b> [x](https://a.b)\n\n### Два'}}])
        self.assertEqual(html.count('class="frame"'), 3)
        self.assertEqual(re.findall(r'data-frame="(\d)"', html), list('235146'))
        self.assertIn('<figcaption>&lt;b&gt; <a href="https://a.b">x</a></figcaption>', html)
        self.assertIn('<h4>Два</h4>', html)
        self.assertIn('6 photos', html)


if __name__ == '__main__':
    unittest.main()
