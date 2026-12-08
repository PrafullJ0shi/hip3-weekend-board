"""Screenshots of the live (or local) site, desktop and mobile."""
import sys
from playwright.sync_api import sync_playwright

url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8951/"
out = sys.argv[2] if len(sys.argv) > 2 else "shots"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    for name, vp, mobile in (("desktop", {"width": 1280, "height": 900}, False), ("mobile", {"width": 390, "height": 844}, True)):
        c = b.new_context(viewport=vp, device_scale_factor=2 if mobile else 1, is_mobile=mobile, has_touch=mobile, color_scheme="light")
        pg = c.new_page()
        msgs = []
        pg.on("console", lambda m: msgs.append(m.text) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: msgs.append(str(e)))
        pg.goto(url, wait_until="networkidle")
        pg.wait_for_timeout(1500)
        pg.screenshot(path=f"{out}/{name}-top.png")
        pg.screenshot(path=f"{out}/{name}-full.png", full_page=True)
        print(name, "scrollWidth", pg.evaluate("document.documentElement.scrollWidth"), "clientWidth", pg.evaluate("document.documentElement.clientWidth"), msgs[:5])
        c.close()
    b.close()
