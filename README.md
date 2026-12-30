### Hi there 👋

My links: 
 - telegram: [Denis Malin](https://t.me/denis_malin)
 - channel: [A cod in the percolator](https://t.me/cod_percolator)

My pet projects:
 - [@spotify_share_bot](https://t.me/spotify_share_bot) - share spotify music, [code](https://github.com/skar404/spotify_share)
 - [@send_id_bot](https://t.me/send_id_bot) - get user/group telegram id, [code](https://github.com/skar404/telegram-get-id)
 - in developing hoba hoba bot, [code](https://github.com/skar404/hoba-hoba), is post RSS podcast feed to telegram

<!--
**skar404/skar404** is a ✨ _special_ ✨ repository because its `README.md` (this file) appears on your GitHub profile.

Here are some ideas to get you started:

- 🔭 I’m currently working on ...
- 🌱 I’m currently learning ...
- 👯 I’m looking to collaborate on ...
- 🤔 I’m looking for help with ...
- 💬 Ask me about ...
- 📫 How to reach me: ...
- 😄 Pronouns: ...
- ⚡ Fun fact: ...
-->

### Glitchy Camera website

Edit the site in `camera/`. After publishing the portfolio from `main`, publish the same directory to the GitHub Pages site for `glitchy.camera`:

```sh
git subtree push --prefix=camera https://github.com/skar404/glitchy-camera-site.git main
```

### Homepage, posts and languages

The homepage and `404.html` are generated in every language of `_blog/words/`, the blog at `malina.page/posts/` in the ten languages that have its words; from the other homepages the links lead to the English blog, from a regional variant such as `/es-MX/` to the blog in its language. English stands at the root, the others under their code, such as `/de/` and `/de/posts/`. Do not edit the resulting pages. Edit the files in `_blog/` and rebuild:

- `home.html`, `page.html`, `post.html`, `404.html`: the templates; `viewer.html` is the photo viewer of the blog
- `projects.json`: the names, icons, links and order of the projects, once for all languages
- `words/de.json`: the words of the interface and the descriptions of the projects in one language; a new file adds a language, and without the words of the blog, such as `months`, only its homepage and 404 page
- `posts.json`: the posts

The languages, their codes, names and order are the same for all products: see [_docs/languages.md](_docs/languages.md).

```sh
python3 _blog/blog.py build
python3 _blog/test_blog.py
```

Take a new post from the Telegram channel by its number (needs ImageMagick for photos):

```sh
python3 _blog/blog.py add 1350
```

The post appears in Russian. Add the other languages next to `ru` in `_blog/posts.json`, a `title` in the same languages if the post needs a heading, and rebuild.

The photos are WebP, 800 pixels on the long side. An album can also have larger copies, such as `1347-01-1200.webp` and `1347-01-2000.webp`: put `"large": [1200, 2000]` in the photo in `_blog/posts.json`. They load only when a reader opens a frame.

The two newest years are on `/posts/`, each older year has its own page such as `/posts/2024/`, and scrolling to the end of a page adds the next year to it.

A post of 100 words or more in Russian (`page_words` in `_blog/settings.json`) also has a page of its own in English and Russian, such as `/posts/coffee-ritual/`, and the archive in these languages shows only its beginning. The build gives a new long post its address and title from the first line and prints them: check them in `_blog/posts.json` (`page`) or in the editor before publishing, and do not change the address later. In `page`, `"open": true` shows the whole post in the archive as well, and `"preview": [1, 6]` puts these photos beside the beginning. `"page": false` keeps a post in the archive only.

The build also writes `/posts/feed.xml` and `/ru/posts/feed.xml`, `sitemap.xml` and the sitemaps it lists. Search engines get only `INDEXED_LOCALES` in `_blog/blog.py`; the other languages stay on the site as `noindex`. Check the result:

```sh
python3 _blog/check_seo.py . https://malina.page en,ru --old origin/main
```

A long story can have subheadings (`### Name`) and photos between its paragraphs: `![3-5,8] caption` as a paragraph of its own.

An album shows up to six frames in the feed, as many as stay large, and the whole series opens on click. To show eight frames of post 1336 (stored as `show` in `_blog/posts.json`):

```sh
python3 _blog/blog.py show 1336 8
```

To choose the frames, their order and rows in the browser, and the rules for all albums (`_blog/settings.json`), run the editor and open the address it prints. It works only on this computer and is not part of the site:

```sh
python3 _blog/edit.py
```
