import os

from santoahorro_scrapers.base.client import check_not_blocked, validate_outbound_url


class BrowserUnavailableError(RuntimeError):
    """Raised when USE_BROWSER=true is unset or Playwright is not installed."""


def fetch_rendered_html(
    url: str,
    *,
    wait_ms: int = 3500,
    timeout_ms: int = 25000,
) -> str:
    """Fetch client-rendered HTML via ephemeral Playwright Chromium (gated by USE_BROWSER=true)."""
    if os.getenv("USE_BROWSER", "").lower() != "true":
        raise BrowserUnavailableError(
            "Playwright scraping is disabled; set USE_BROWSER=true on the scrapers_browser worker."
        )

    validate_outbound_url(url, resolve_dns=True)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise BrowserUnavailableError(
            "Playwright is not installed. Install with `santoahorro-scrapers[browser]`."
        ) from exc

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--disable-dev-shm-usage"])
        try:
            context = browser.new_context(locale="es-AR", viewport={"width": 1280, "height": 800})
            page = context.new_page()
            page.route(
                "**/*.{png,jpg,jpeg,webp,gif,woff,woff2,mp4}",
                lambda route: route.abort(),
            )
            response = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(wait_ms)
            html = page.content()
            status = response.status if response else 200
            check_not_blocked(url, status, html)
            return html
        finally:
            browser.close()
