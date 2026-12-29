# Languages of the products

One list of languages for every product on malina.page: apps, sites, browser extensions and store pages. It has three levels.

## Levels

| Level | Languages | What is translated |
|---|---|---|
| Core | 10 | Everything, including long texts that keep changing: a blog, help, support answers |
| Full | 58, the core included | The interface of an app, its homepage, its error page |
| Regional | 6, on top of the full level | Only apps and their own sites, when the wording really differs: `ar-EG`, `en-AU`, `en-CA`, `en-GB`, `es-MX`, `fr-CA` |

A product takes a whole level. Until it reaches the core level it stays in English, plus the languages it already has.

## Rules

- The code is the BCP 47 tag from the tables: `pt-BR`, `zh-Hans`, `nb`. Not `pt`, `zh-CN` or `no`. Stores and extensions that need another spelling get it from the tables.
- On a site English stands at the root and the others under their code: `/de/`, `/zh-Hans/`. Every page has `lang`, `hreflang` for its languages and `x-default` for English. `fil`, `pcm` and `yue` are left out of `hreflang`: search engines take only two-letter codes there.
- An app takes the language from the system, a site from the address. A regional variant falls back to its language, and an unknown one to English.
- A link to another product leads to its page in the same language if there is one, otherwise to the English page. A released product that is only in English is marked "in English".
- Arabic, Hebrew, Urdu and Shahmukhi Punjabi mirror the whole page. Names, handles and addresses in Latin letters stay left to right.
- Product names are not translated. Neither are Reels, Shorts, Safari, iPhone and other names of brands.
- Machine translations that no native speaker has read are allowed for the interface. In a blog or an article they are marked as machine translations.

## Switching the language

On a site:

- The switch is the last item of the header, on every page that has a translation, on a phone too. It is a `<details>` with links, so it works without scripts.
- The button is the name of the current language and a chevron: no flag, no icon, no fill. Its label for screen readers is "Language: Deutsch" in the language of the page.
- The menu shows a language by its own name, as in the tables. The core languages come first, in the order of the table, Russian the last of them; the others follow after a line, sorted by name. Regional variants stand next to their language. A menu of up to ten languages has no line, and Russian closes it.
- The current language is bold and has `aria-current="page"`.
- A link leads to the same page in the other language, not to the homepage.
- The menu closes on Escape and on a click outside.
- The address decides. The site does not redirect by the language of the browser, so a shared link and the English root always open what they say.
- The error page is in the language of the address.

In an app the language is changed in the system settings of the app. A picker of its own is only for a product without them, such as a Telegram app, and follows the same names and order.

## Core level

| Code | Name in menus | English name | App Store | Browser extension | Note |
|---|---|---|---|---|---|
| `en` | English | English | `en-US` | `en` | |
| `be` | Беларуская | Belarusian | – | `be` | |
| `uk` | Українська | Ukrainian | `uk` | `uk` | |
| `es` | Español | Spanish | `es-ES` | `es` | |
| `de` | Deutsch | German | `de-DE` | `de` | |
| `fr` | Français | French | `fr-FR` | `fr` | |
| `pt-BR` | Português (Brasil) | Portuguese (Brazil) | `pt-BR` | `pt_BR` | |
| `ja` | 日本語 | Japanese | `ja` | `ja` | |
| `zh-Hans` | 简体中文 | Chinese (Simplified) | `zh-Hans` | `zh_CN` | |
| `ru` | Русский | Russian | `ru` | `ru` | |

## The rest of the full level

| Code | Name in menus | English name | App Store | Browser extension | Note |
|---|---|---|---|---|---|
| `id` | Bahasa Indonesia | Indonesian | `id` | `id` | |
| `ms` | Bahasa Melayu | Malay | `ms` | `ms` | |
| `ca` | Català | Catalan | `ca` | `ca` | |
| `da` | Dansk | Danish | `da` | `da` | |
| `fil` | Filipino | Filipino | – | `fil` | |
| `ha` | Hausa | Hausa | – | `ha` | |
| `hr` | Hrvatski | Croatian | `hr` | `hr` | |
| `it` | Italiano | Italian | `it` | `it` | |
| `sw` | Kiswahili | Swahili | – | `sw` | |
| `lt` | Lietuvių | Lithuanian | – | `lt` | |
| `hu` | Magyar | Hungarian | `hu` | `hu` | |
| `pcm` | Naijá | Nigerian Pidgin | – | `pcm` | |
| `nl` | Nederlands | Dutch | `nl-NL` | `nl` | |
| `nb` | Norsk bokmål | Norwegian Bokmål | `no` | `nb` | |
| `pl` | Polski | Polish | `pl` | `pl` | |
| `pt-PT` | Português (Portugal) | Portuguese (Portugal) | `pt-PT` | `pt_PT` | |
| `ro` | Română | Romanian | `ro` | `ro` | |
| `sk` | Slovenčina | Slovak | `sk` | `sk` | |
| `sl` | Slovenščina | Slovenian | `sl-SI` | `sl` | |
| `fi` | Suomi | Finnish | `fi` | `fi` | |
| `sv` | Svenska | Swedish | `sv` | `sv` | |
| `vi` | Tiếng Việt | Vietnamese | `vi` | `vi` | |
| `tr` | Türkçe | Turkish | `tr` | `tr` | |
| `cs` | Čeština | Czech | `cs` | `cs` | |
| `el` | Ελληνικά | Greek | `el` | `el` | |
| `ky` | Кыргызча | Kyrgyz | – | `ky` | |
| `kk` | Қазақша | Kazakh | – | `kk` | |
| `hy` | Հայերեն | Armenian | – | `hy` | |
| `he` | עברית | Hebrew | `he` | `he` | right to left |
| `ur` | اردو | Urdu | `ur-PK` | `ur` | right to left |
| `ar` | العربية | Arabic | `ar-SA` | `ar` | right to left |
| `pa-Arab` | پنجابی (شاہ مکھی) | Punjabi (Shahmukhi) | – | `pa_Arab` | right to left |
| `ne` | नेपाली | Nepali | – | `ne` | |
| `mr` | मराठी | Marathi | `mr-IN` | `mr` | |
| `hi` | हिन्दी | Hindi | `hi` | `hi` | |
| `bn` | বাংলা | Bangla | `bn-BD` | `bn` | |
| `pa` | ਪੰਜਾਬੀ | Punjabi (Gurmukhi) | `pa-IN` | `pa` | |
| `gu` | ગુજરાતી | Gujarati | `gu-IN` | `gu` | |
| `or` | ଓଡ଼ିଆ | Odia | `or-IN` | `or` | |
| `ta` | தமிழ் | Tamil | `ta-IN` | `ta` | |
| `te` | తెలుగు | Telugu | `te-IN` | `te` | |
| `kn` | ಕನ್ನಡ | Kannada | `kn-IN` | `kn` | |
| `ml` | മലയാളം | Malayalam | `ml-IN` | `ml` | |
| `th` | ไทย | Thai | `th` | `th` | |
| `ka` | ქართული | Georgian | – | `ka` | |
| `yue` | 粵語 | Cantonese | – | `yue` | |
| `zh-Hant` | 繁體中文 | Chinese (Traditional) | `zh-Hant` | `zh_TW` | |
| `ko` | 한국어 | Korean | `ko` | `ko` | |

A dash means that App Store Connect has no such language for a product page; the app itself can still be translated.

## Adding or changing a language

1. Add `_blog/words/<code>.json` here and the row in this document, then run `python3 _blog/blog.py build`.
2. Run `python3 _blog/test_blog.py`: it fails if this document and the site disagree on the codes, the names or the levels.
