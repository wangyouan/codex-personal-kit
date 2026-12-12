"""Print a locally generated, text-based SVG to a new single-page PDF."""
import argparse
import base64
import io
from pathlib import Path
import re
from xml.etree import ElementTree as ET


def convert(svg_path, destination, browser_channel):
    from playwright.sync_api import sync_playwright
    from pypdf import PdfReader

    if destination.exists() or destination.suffix.lower() != ".pdf":
        raise ValueError("Choose a new output path ending in .pdf.")
    svg = svg_path.read_bytes()
    root = ET.fromstring(svg)
    if root.tag != "{http://www.w3.org/2000/svg}svg" or not root.findall(".//{*}text"):
        raise ValueError("Expected the local renderer's SVG with text labels.")
    if any(node.tag.split("}")[-1] in {"image", "script", "foreignObject"} for node in root.iter()):
        raise ValueError("Expected a local text/shape diagram without images, scripts or HTML.")
    w, h = [root.attrib[k].removesuffix("px") for k in ("width", "height")]
    if not all(re.fullmatch(r"\d+(\.\d+)?", v) and 0 < float(v) <= 12000 for v in (w, h)):
        raise ValueError("Use numeric SVG dimensions in pixels.")
    data = base64.b64encode(svg).decode("ascii")
    html = (f'<style>@page {{size:{w}px {h}px;margin:0}}body{{margin:0}}img{{display:block}}</style>'
            f'<img src="data:image/svg+xml;base64,{data}" width="{w}" height="{h}">')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=browser_channel, headless=True)
        try:
            page = browser.new_page(java_script_enabled=False, offline=True)
            page.set_content(html, wait_until="load")
            pdf = page.pdf(print_background=True, prefer_css_page_size=True)
        finally:
            browser.close()
    reader = PdfReader(io.BytesIO(pdf))
    if len(reader.pages) != 1 or not reader.pages[0].extract_text().strip():
        raise ValueError("The PDF must contain one page with selectable labels.")
    with destination.open("xb") as out:
        out.write(pdf)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("svg", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--channel", choices=["chrome", "msedge", "chromium"], default="msedge")
    args = parser.parse_args()
    convert(args.svg, args.destination, args.channel)
    print(args.destination)
