"""Scrapling Playground — local web UI for fetch & extract."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

STATIC_DIR = Path(__file__).parent / "static"
MAX_CONTENT_CHARS = 500_000
DEFAULT_TIMEOUT = 30

FetcherMode = Literal["http", "stealthy"]
OutputFormat = Literal["markdown", "html", "text", "json_fields"]

app = FastAPI(title="Scrapling Playground", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ScrapeRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)
    mode: FetcherMode = "http"
    css_selector: Optional[str] = Field(default=None, max_length=512)
    output: OutputFormat = "markdown"
    ai_targeted: bool = False
    fields: Optional[dict[str, str]] = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        value = value.strip()
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("URL must start with http:// or https://")
        host = (parsed.hostname or "").lower()
        if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
            raise ValueError("Localhost URLs are not allowed")
        if re.match(r"^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[0-1])\.)", host):
            raise ValueError("Private network URLs are not allowed")
        return value


class ScrapeResponse(BaseModel):
    url: str
    status: int
    mode: FetcherMode
    output: OutputFormat
    css_selector: Optional[str]
    content: str | list | dict
    meta: dict


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict:
    return {"ok": True, "app": "scrapling-playground"}


@app.get("/api/presets")
async def presets() -> list[dict]:
    return [
        {
            "id": "quotes",
            "label": "Quotes to Scrape",
            "url": "https://quotes.toscrape.com/",
            "css_selector": ".quote",
            "output": "markdown",
            "mode": "http",
            "blurb": "Classic demo site — extract quote cards",
        },
        {
            "id": "books",
            "label": "Books to Scrape",
            "url": "https://books.toscrape.com/",
            "css_selector": "article.product_pod",
            "output": "text",
            "mode": "http",
            "blurb": "Product tiles with titles and prices",
        },
        {
            "id": "example",
            "label": "Example.com",
            "url": "https://example.com/",
            "css_selector": "h1, p",
            "output": "markdown",
            "mode": "http",
            "blurb": "Minimal page — good smoke test",
        },
    ]


def _extract(page, output: OutputFormat, css_selector: Optional[str], ai_targeted: bool, fields: Optional[dict]):
    from scrapling.core.shell import Convertor

    if output == "json_fields":
        if not fields:
            raise HTTPException(status_code=400, detail="fields map is required for json_fields output")
        scope = page.css(css_selector) if css_selector else [page]
        rows = []
        for node in scope:
            row = {}
            for key, selector in fields.items():
                value = node.css(selector).get()
                row[key] = None if value is None else str(value)
            rows.append(row)
        return rows

    chunks = list(
        Convertor._extract_content(
            page,
            extraction_type=output,  # type: ignore[arg-type]
            css_selector=css_selector,
            main_content_only=ai_targeted,
        )
    )
    text = ("\n\n" if output == "markdown" else "").join(filter(None, chunks))
    if len(text) > MAX_CONTENT_CHARS:
        text = text[:MAX_CONTENT_CHARS] + "\n\n… truncated …"
    return text


@app.post("/api/scrape", response_model=ScrapeResponse)
async def scrape(body: ScrapeRequest) -> ScrapeResponse:
    try:
        if body.mode == "http":
            from scrapling.fetchers import Fetcher

            page = Fetcher.get(body.url, timeout=DEFAULT_TIMEOUT, stealthy_headers=True)
        else:
            from scrapling.fetchers import StealthyFetcher

            page = StealthyFetcher.fetch(
                body.url,
                headless=True,
                network_idle=False,
                timeout=DEFAULT_TIMEOUT * 1000,
            )
    except Exception as exc:  # noqa: BLE001 — surface fetch errors to the UI
        raise HTTPException(status_code=502, detail=f"Fetch failed: {exc}") from exc

    try:
        content = _extract(page, body.output, body.css_selector, body.ai_targeted, body.fields)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Extract failed: {exc}") from exc

    status = getattr(page, "status", 200) or 200
    encoding = getattr(page, "encoding", "utf-8")
    return ScrapeResponse(
        url=body.url,
        status=int(status),
        mode=body.mode,
        output=body.output,
        css_selector=body.css_selector,
        content=content,
        meta={
            "encoding": encoding,
            "ai_targeted": body.ai_targeted,
            "chars": len(content) if isinstance(content, str) else None,
            "items": len(content) if isinstance(content, list) else None,
        },
    )


def main() -> None:
    import uvicorn

    uvicorn.run("server:app", host="127.0.0.1", port=8765, reload=False)


if __name__ == "__main__":
    main()
