"""Check a generated Draw.io source and its sibling SVG and PNG locally."""
import argparse
from html import unescape
import json
from pathlib import Path
import re
from urllib.parse import unquote
from xml.etree import ElementTree as ET

from PIL import Image
from validate_drawio import check_page


def normalized(s):
    return "".join(unescape(s).split())


def source_marker(text):
    # diagrams.net embeds mxfile XML directly or percent encoded in some exports.
    return re.search(r"<(?:mxfile|mxGraphModel)(?:\s|>)", unescape(unquote(text)), re.I)


def check(path):
    root = ET.parse(path).getroot()
    pages = root.findall("diagram")
    if len(pages) != 1:
        raise ValueError("Expected one uncompressed generated diagram per file.")
    page = pages[0]
    errors, warnings = check_page(page)
    cells = page.findall("./mxGraphModel/root/mxCell")
    vertices = [c for c in cells if c.get("vertex") == "1"]
    if not vertices:
        raise ValueError("No editable vertices found. Export an uncompressed source.")
    findings = errors + warnings
    for cell in cells:
        if cell.get("visible") == "0":
            findings.append({"severity": "warning", "code": "HIDDEN", "subject": cell.get("id")})
    svg = path.with_suffix(".svg").read_text(encoding="utf-8-sig")
    tree = ET.fromstring(svg)
    if tree.tag.split("}")[-1] != "svg":
        raise ValueError("Unexpected SVG root.")
    if source_marker(svg) or tree.get("content"):
        findings.append({"severity": "warning", "code": "CHECK-SVG-SOURCE"})
    # In this renderer labels can be split over <tspan> or HTML text fragments.
    labels = normalized("".join(tree.itertext()))
    for cell in vertices:
        label = normalized(re.sub(r"</?[a-zA-Z][^>]*>", "", cell.get("value", "")))
        if label and label not in labels:
            findings.append({"severity": "warning", "code": "CHECK-SVG-LABEL", "subject": cell.get("id")})
    with Image.open(path.with_suffix(".png")) as im:
        if im.format != "PNG":
            raise ValueError("Expected a PNG preview.")
        im.load()
        if any(key.lower() in {"mxfile", "mxgraphmodel", "drawio"} or source_marker(val)
               for key, val in im.text.items()):
            findings.append({"severity": "warning", "code": "CHECK-PNG-SOURCE"})
    return {"vertices": len(vertices), "edges": sum(c.get("edge") == "1" for c in cells),
            "errors": len(errors), "warnings": len(findings) - len(errors), "findings": findings}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    args = ap.parse_args()
    try:
        result = check(args.source)
    except (OSError, ET.ParseError, ValueError) as exc:
        ap.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(int(bool(result["errors"])))
