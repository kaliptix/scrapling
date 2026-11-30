# Scrapling Playground UI

A local web UI for Scrapling: fetch a page, apply a CSS selector, and extract Markdown, HTML, text, or JSON fields.

## Requirements

```bash
pip install -e ".[fetchers,shell]"
pip install -r ui/requirements.txt
```

Browser-based (`Stealthy`) fetches also need:

```bash
scrapling install
```

## Run

From the repository root:

```bash
python ui/server.py
```

Or:

```bash
scrapling ui
```

Then open [http://127.0.0.1:8765](http://127.0.0.1:8765).

The server binds to `127.0.0.1` only and rejects localhost/private-network target URLs.

## Features

- HTTP (`Fetcher`) and stealthy browser (`StealthyFetcher`) modes
- Optional CSS selector filtering
- Markdown / HTML / text / JSON field-map output
- AI-targeted cleaning (main content)
- One-click presets for common demo sites
