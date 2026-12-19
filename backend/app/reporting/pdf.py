from playwright.sync_api import sync_playwright


def render_html_template_pdf(html: str) -> bytes:
    """Print the filled HTML so its CSS and page layout reach the PDF."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                accept_downloads=False,
                java_script_enabled=False,
                viewport={"width": 1280, "height": 1600},
            )
            # Keep printing self-contained and prevent
            # scripts or remote resources from executing or being fetched.
            page.route("**/*", lambda route: route.abort() if route.request.resource_type in {
                "document", "script", "image", "font", "stylesheet", "media", "fetch", "xhr", "websocket"
            } else route.continue_())
            page.set_content(html, wait_until="load", timeout=15000)
            page.emulate_media(media="print")
            pdf = page.pdf(
                format="A4",
                print_background=True,
                prefer_css_page_size=True,
                display_header_footer=False,
            )
        finally:
            browser.close()
    if not pdf.startswith(b"%PDF-"):
        raise RuntimeError("Chromium에서 유효한 PDF를 만들지 못했습니다.")
    return pdf
