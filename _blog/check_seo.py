#!/usr/bin/env python3
"""Check what a built site tells search engines. Works on the folder of any of our sites; nothing is sent to the network.

  python3 _blog/check_seo.py <folder> <https://site> <en,ru,…> [--old HEAD] [--moving /]

Sitemaps: valid XML, sitemap.xml lists the others, robots.txt leads to it, every address is a page without noindex, with itself as
canonical, in one of the languages, and is listed once. hreflang: mutual, without noindex pages, in the languages of the list and x-default.
Nothing is lost: every page and address of the sitemap of the commit --old is still there.
--moving are addresses that the server redirects by the language of the browser: a file there is not checked, x-default may lead there.
Prints how many addresses were in the sitemap and how many are, by language.
"""
import argparse
import collections
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

NS = '{http://www.sitemaps.org/schemas/sitemap/0.9}'


class Head(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.lang, self.canonical, self.hreflang, self.noindex, self.moved = None, [], [], False, False
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = {k: v or '' for k, v in attrs}
        rel = a.get('rel', '').lower().split()
        if tag == 'html':
            self.lang = a.get('lang')
        elif tag == 'link' and 'canonical' in rel:
            self.canonical.append(a.get('href'))
        elif tag == 'link' and 'alternate' in rel and 'hreflang' in a:
            self.hreflang.append((a['hreflang'], a.get('href')))
        elif tag == 'meta' and a.get('name', '').lower() in ('robots', 'googlebot', 'bingbot'):
            self.noindex |= bool(set(re.split(r'[\s,]+', a.get('content', '').lower())) & {'noindex', 'none'})
        elif tag == 'meta' and a.get('http-equiv', '').lower() == 'refresh':
            self.moved = True


def file_of(root, url):
    """The file behind an address: /de/, /de/privacy and /de/privacy.html all work."""
    path = root / urlsplit(url).path.lstrip('/')
    return next((p for p in (path / 'index.html', path, path.with_name(path.name + '.html')) if p.is_file()), None)


def locations(text, tag):
    root = ET.fromstring(text)
    return root.tag == f'{NS}{tag}', [n.text.strip() for n in root.iter(f'{NS}loc')]


def check(root, base, languages, old=None, moving=()):
    root, base, errors, heads = Path(root).resolve(), base.rstrip('/'), [], {}

    def head(url):
        file = file_of(root, url)
        if file and file not in heads:
            heads[file] = Head(file.read_text(encoding='utf-8'))
        return heads.get(file)

    def git(*args):
        return subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True, check=True).stdout

    def language(url):
        page = head(url)
        return page.lang if page else '?'

    # Every XML file, sitemaps and feeds
    for file in [p for p in root.rglob('*.xml') if not any(part.startswith(('.', '_')) for part in p.relative_to(root).parts)]:
        try:
            ET.parse(file)
        except ET.ParseError as e:
            errors.append(f'{file.relative_to(root)}: {e}')
    listed = []
    if not (root / 'sitemap.xml').is_file():
        errors.append('sitemap.xml: missing')
    elif not errors:
        is_index, maps = locations((root / 'sitemap.xml').read_text(encoding='utf-8'), 'sitemapindex')
        if not is_index or not maps:
            errors.append('sitemap.xml: not an index of sitemaps')
        for url in maps if is_index else []:
            file = root / urlsplit(url).path.lstrip('/')
            if not url.startswith(base + '/') or not file.is_file():
                errors.append(f'sitemap.xml: {url} is missing')
                continue
            is_set, urls = locations(file.read_text(encoding='utf-8'), 'urlset')
            if not is_set or not urls:
                errors.append(f'{file.name}: no addresses')
            listed += urls
        for file in root.glob('sitemap-*.xml'):
            if f'{base}/{file.name}' not in maps:
                errors.append(f'{file.name}: not in sitemap.xml')
    robots = root / 'robots.txt'
    if not robots.is_file() or f'Sitemap: {base}/sitemap.xml' not in robots.read_text(encoding='utf-8').splitlines():
        errors.append('robots.txt: no line with sitemap.xml')
    elif re.search(r'(?mi)^disallow:\s*\S', robots.read_text(encoding='utf-8')):
        errors.append('robots.txt: a closed page cannot be read, so its noindex is not seen')

    errors += [f'{url}: twice in the sitemaps' for url, n in collections.Counter(listed).items() if n > 1]
    for url in listed:
        page = head(url)
        if url in [base + m for m in moving]:
            errors.append(f'{url}: in the sitemap, but it redirects')
        elif not url.startswith(base + '/') or not page:
            errors.append(f'{url}: in the sitemap, but there is no page')
        elif page.noindex:
            errors.append(f'{url}: in the sitemap, but noindex')
        elif page.canonical != [url]:
            errors.append(f'{url}: in the sitemap, but the canonical is {page.canonical}')
        elif page.lang not in languages:
            errors.append(f'{url}: in the sitemap, but {page.lang} is not in the list of languages')

    # Every page, also those in no sitemap
    pages = [p for p in root.rglob('*.html') if not any(part.startswith(('.', '_')) for part in p.relative_to(root).parts)]
    unseen = [file_of(root, m) for m in moving]   # the server redirects before anyone gets these files
    for file in pages:
        name = '/' + str(file.relative_to(root))
        page = head(name)
        if page.moved or file in unseen:
            continue
        if len(page.canonical) > 1:
            errors.append(f'{name}: several canonicals')
        for url in page.canonical:
            if url.startswith(base + '/'):
                target = head(url)
                if not target:
                    errors.append(f'{name}: the canonical {url} is missing')
                elif target.canonical != [url] or (target.noindex and target is not page):
                    errors.append(f'{name}: the canonical {url} is not a page for search')
        if not page.hreflang:
            continue
        if page.noindex or [url for url in page.canonical if head(url) is not page]:
            errors.append(f'{name}: hreflang on a page that is not for search')
        codes = [code for code, _ in page.hreflang]
        if len(set(codes)) != len(codes) or 'x-default' not in codes or page.lang not in codes or set(codes) - {'x-default', *languages}:
            errors.append(f'{name}: hreflang is for {codes}')
        for code, url in page.hreflang:
            target = head(url)
            if code == 'x-default' and url in [base + m for m in moving]:
                continue
            if not url.startswith(base + '/') or not target:
                errors.append(f'{name}: hreflang {code} leads to {url}, which is missing')
            elif target.noindex:
                errors.append(f'{name}: hreflang {code} leads to {url}, which is noindex')
            elif sorted(target.hreflang) != sorted(page.hreflang):
                errors.append(f'{name}: hreflang {code} is not mutual with {url}')
            elif code != 'x-default' and target.lang != code:
                errors.append(f'{name}: hreflang {code} leads to a page in {target.lang}')

    before = []
    if old:
        files = git('ls-tree', '-r', '--name-only', old, '.').splitlines()
        lost = [f for f in files if f.endswith(('.html', '.xml')) and not f.startswith(('_', '.')) and not (root / f).is_file()]
        errors += [f'{f}: was in {old}, now missing' for f in lost]
        if 'sitemap.xml' in files:
            is_index, before = locations(git('show', f'{old}:./sitemap.xml'), 'sitemapindex')
            if is_index:
                before = [u for m in before for u in locations(git('show', f'{old}:./{urlsplit(m).path.lstrip("/")}'), 'urlset')[1]]
            errors += [f'{u}: was in the sitemap of {old}, now missing' for u in before if not file_of(root, u) and u not in [base + m for m in moving]]
    count = lambda urls: collections.Counter(map(language, urls))
    return errors, count(before), count(listed), {
        'pages': len(pages), 'noindex': sum(h.noindex for h in heads.values()),
        'canonical elsewhere': sum(bool(h.canonical) and h.canonical[0].startswith(base) and head(h.canonical[0]) is not h for h in heads.values())}


if __name__ == '__main__':
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument('folder')
    ask.add_argument('base')
    ask.add_argument('languages')
    ask.add_argument('--old', help='a commit to compare with')
    ask.add_argument('--moving', nargs='*', default=[])
    a = ask.parse_args()
    languages = a.languages.split(',')
    errors, before, after, total = check(a.folder, a.base, languages, a.old, a.moving)
    gone = [l for l in before if l not in after]
    print(a.base, *(f'{k}: {v}' for k, v in total.items()), sep=' · ')
    print(f'  in the sitemaps: {sum(before.values())} before, {sum(after.values())} now')
    for l in languages:
        print(f'  {l:8} {before[l]:4} → {after[l]}')
    if gone:
        print(f'  {len(gone)} other languages: {sum(before[l] for l in gone)} → 0')
    for e in errors[:40]:
        print('  ERROR', e)
    print(f'  {len(errors)} errors' if errors else '  OK')
    sys.exit(bool(errors))
