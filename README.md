# webfreeze.

**Keep the web.** A local-first archive studio for pages you have permission to preserve.

Webfreeze renders a page in Chromium, gathers available resources, and saves the result as an offline HTML document. A small site can be stored in a single HTML reader, with each page isolated from the others. No account or paid API required.

## Run locally

Python 3.10+ and an internet connection are required for initial setup.

**macOS / Linux**

```sh
bash start.command
```

**Windows**

Open `start.bat`, or run it from Command Prompt.

The launcher creates a virtual environment and installs the dependencies and Chromium. Open <http://127.0.0.1:8765> if the browser does not open automatically. Use `Ctrl+C` in the terminal to stop it. On Linux, missing system libraries can be installed with `python -m playwright install --with-deps chromium` inside the virtual environment.

Alternatively, install manually:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m webfreeze.server
```

On Windows use `py -3 -m venv .venv` and `.venv\Scripts\activate`. A different local port can be selected with `python -m webfreeze.server --port 8766 --no-open`. `WEBFREEZE_CHROMIUM` can point to an existing compatible Chromium binary. Run as a normal user.

## Capture

1. Enter a public URL for content you own or have permission to archive.
2. Select a viewport and either **Linked website** (default, 12 pages, up to 24 same-origin pages) or **Single page**.
3. Choose deep capture, visual comparison and optional ZIP export. Confirm authorization.
4. Download the HTML, ZIP or capture report. Open the HTML directly in a modern browser.

Linked website rewrites ordinary same-origin content links to archived pages. Original navigation menus, linked logos, project cards containing anchors, and declarative links (`role="link"` with `data-href` or `data-url`) can navigate within the same downloaded HTML. The browser back/forward buttons and cross-page fragments are supported. The small Saved pages menu is a fallback. The studio previews the complete collection in a sandbox. Only two fixed, hash-pinned scripts implement local navigation; original website scripts are never replayed. Uncaptured destinations are disabled and listed in the capture report. ZIP export contains HTML and a JSON report, not the original source repository.

Deep capture performs bounded scrolling, captures compatible canvas pixels, records inline and adopted stylesheets, selects the rendered image source, and preserves available CSS, fonts, media and images. Original active scripts are removed from the exported document; forms are disabled. Password pages are rejected. Some native browser interactions, such as fragment links and disclosure elements, can remain.

The visual audit compares the original and offline first viewport (900 CSS pixels high). Red shows pixels whose largest RGB channel difference exceeds 16. The exact and tolerance scores describe the sampled pixels, not functional equivalence. The archive label, disabled forms and changing content can affect these scores. The collection audit covers the first page only, before adding the reader controls.

## CLI

After activating the virtual environment:

```sh
python -m webfreeze capture https://example.com/ --authorized --pages 1 -o archive.html
python -m webfreeze capture https://example.com/ --authorized --pages 4 -o collection.zip
python -m webfreeze capture https://example.com/ --authorized --width 390 --no-visual -o mobile.html
```

Use `--no-deep` for a lighter capture and `--force` to replace an existing file. The report includes a SHA-256 digest of the exported HTML. ZIP contains `index.html` and `capture.json`. The CLI also prints the report without screenshot images.

## Limits

This is an experimental archive tool, not a universal website copier. It cannot retrieve private server code or databases, and does not preserve live APIs, accounts, payment flows, arbitrary JavaScript, protected media, closed shadow DOM, embedded external frames or every CSS feature. Canvas snapshots require origin-clean canvases; dynamic styles are best effort. A page may be incomplete because of resource limits, access restrictions, delayed content or unsupported formats.

A single resource is limited to 8 MB, collected resources to 40 MB per page, and the rendered document to 16 MB. CSS expansion, inline embedding, request count, collection size and page count also have bounds. Collection time is a soft budget checked between pages, not an absolute deadline. Reports include missing resources and skipped pages. Collections follow ordinary same-origin content links without query strings; this is a bounded sample, not an exhaustive crawl. Links to other origins, query-driven routes, authentication and payment paths are excluded. JavaScript-only event handlers, hash-based SPA routing, interactive application state and live backend actions are not recreated. Normal history-based SPA routes can be captured when rendered as ordinary links and directly accessible. The navigation report counts eligible link occurrences, not every clickable control; it does not claim functional equivalence.

Do not use the studio to archive private data or impersonate a website. Keep the provenance label. Do not expose the local service to the internet. See [SECURITY.md](SECURITY.md) for the threat model and known limitations.

## Development

```sh
python -m unittest discover -s tests -v
WEBFREEZE_BROWSER_TEST=1 python -m unittest discover -s tests -v
```

The second command requires Chromium and enables the browser smoke tests. On Windows PowerShell, set `$env:WEBFREEZE_BROWSER_TEST='1'` first. The CI workflow runs the default suite on Windows, macOS and Linux, and the browser suite on Linux. CI has not yet been run remotely. See [TESTING.md](TESTING.md) for the local verification results and remaining checks.

## License and dependencies

MIT for the original project code. [Playwright](https://github.com/microsoft/playwright-python), [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/) and [Pillow](https://github.com/python-pillow/Pillow) retain their licenses. Chromium and its components have their own licensing terms. [SingleFile](https://github.com/gildas-lormeau/SingleFile) and [Browsertrix](https://github.com/webrecorder/browsertrix-crawler) are related projects; their source is not bundled. Archived content retains its original rights. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Acknowledgements

Created and maintained by Jordi Celaya.

Special thanks to ChatGPT for assisting with software architecture, development, debugging, testing and documentation throughout the early stages of WEBFREEZE.
