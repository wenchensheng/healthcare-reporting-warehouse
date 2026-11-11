"""Draws the star-schema ERD as a standalone SVG (no JavaScript or CDN needed on the site)."""
from __future__ import annotations

from html import escape

ROW, HEAD, W_DIM, W_FACT = 17, 30, 250, 290
COLORS = {"dim_patient": "#2563eb", "dim_provider": "#7c3aed", "dim_department": "#0891b2",
          "dim_payer": "#16a34a", "dim_diagnosis": "#db2777", "dim_date": "#ea580c"}
TOP = ["dim_patient", "dim_provider", "dim_department"]
BOTTOM = ["dim_payer", "dim_diagnosis", "dim_date"]
FACTS = ["fact_appointment", "fact_encounter", "fact_billing_txn"]


def shown_columns(t: dict) -> list[dict]:
    if t["layer"] == "dimension":
        keep = [c for c in t["columns"] if c["role"] in ("PK", "NK")]
        extra = [c for c in t["columns"] if c["role"] not in ("PK", "NK")]
        if t["name"] == "dim_patient":
            pick = [c for c in extra if c["name"] in ("region_type", "primary_payer_id", "valid_from", "valid_to", "is_current")]
        else:
            pick = extra[:3]
        return keep + pick
    keys = [c for c in t["columns"] if c["role"] in ("PK", "FK", "DD")]
    measures = [c for c in t["columns"] if c["role"] == "measure"][:3]
    return keys + measures


def svg_erd(dictionary: dict) -> str:
    tables = {t["name"]: t for t in dictionary["tables"]}
    boxes: dict[str, tuple[float, float, float, float, list[dict]]] = {}
    gap = 40
    xs_dim = [30 + i * (W_DIM + 135) for i in range(3)]
    xs_fact = [10 + i * (W_FACT + 95) for i in range(3)]
    top_h = max(HEAD + ROW * len(shown_columns(tables[n])) + 26 for n in TOP)
    y_fact = 20 + top_h + 110
    fact_h = max(HEAD + ROW * len(shown_columns(tables[n])) + 26 for n in FACTS)
    y_bottom = y_fact + fact_h + 110
    for x, n in zip(xs_dim, TOP):
        cols = shown_columns(tables[n]); boxes[n] = (x, 20, W_DIM, HEAD + ROW * len(cols) + 26, cols)
    for x, n in zip(xs_fact, FACTS):
        cols = shown_columns(tables[n]); boxes[n] = (x, y_fact, W_FACT, HEAD + ROW * len(cols) + 26, cols)
    for x, n in zip(xs_dim, BOTTOM):
        cols = shown_columns(tables[n]); boxes[n] = (x, y_bottom, W_DIM, HEAD + ROW * len(cols) + 26, cols)
    width = xs_fact[-1] + W_FACT + 10
    height = max(b[1] + b[3] for b in boxes.values()) + 30

    edges, parts = [], []
    for fname in FACTS:
        fx, fy, fw, fh, cols = boxes[fname]
        for i, c in enumerate(cols):
            ref = c["references"]
            if not ref:
                continue
            ry = fy + HEAD + ROW * i + ROW / 2 + 4
            dx, dy, dw, dh, _ = boxes[ref]
            color = COLORS.get(ref, "#64748b")
            if ref.startswith("fact_"):
                # fact-to-fact link: side to side
                sx = fx if dx < fx else fx + fw
                ex = dx + dw if dx < fx else dx
                ey = dy + HEAD + ROW / 2 + 4
                mid = (sx + ex) / 2
                edges.append(f'<path class="erd-edge" d="M{sx},{ry} C{mid},{ry} {mid},{ey} {ex},{ey}" stroke="#64748b" stroke-dasharray="5 4" />')
                continue
            sx = fx + fw if (dx + dw / 2) > (fx + fw / 2) else fx
            if ref in TOP:
                ex, ey = dx + dw / 2, dy + dh
                c1 = f"{sx + (25 if sx > fx else -25)},{ry} {ex},{ey + 60}"
            else:
                ex, ey = dx + dw / 2, dy
                c1 = f"{sx + (25 if sx > fx else -25)},{ry} {ex},{ey - 60}"
            edges.append(f'<path class="erd-edge" d="M{sx},{ry} C{c1} {ex},{ey}" stroke="{color}" />')
            edges.append(f'<circle cx="{sx}" cy="{ry}" r="3" fill="{color}" />')

    for name, (x, y, w, h, cols) in boxes.items():
        t = tables[name]
        fact = t["layer"] == "fact"
        color = "#0f172a" if fact else COLORS.get(name, "#475569")
        parts.append(f'<g class="erd-table" data-table="{name}">')
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#fff" stroke="{color}" stroke-width="{2 if fact else 1.5}" />')
        parts.append(f'<path d="M{x},{y + 8} a8,8 0 0 1 8,-8 h{w - 16} a8,8 0 0 1 8,8 v{HEAD - 8} h-{w} z" fill="{color}" />')
        label = name + (f"  (SCD {t['scd'].split()[-1]})" if t["scd"] == "Type 2" else "")
        parts.append(f'<text x="{x + 10}" y="{y + 20}" class="erd-title">{escape(label)}</text>')
        for i, c in enumerate(cols):
            ty = y + HEAD + ROW * i + 16
            tag = {"PK": "PK", "FK": "FK", "NK": "NK", "DD": "DD", "measure": "#"}.get(c["role"], "")
            parts.append(f'<text x="{x + 10}" y="{ty}" class="erd-tag">{tag}</text>')
            parts.append(f'<text x="{x + 36}" y="{ty}" class="erd-col">{escape(c["name"])}</text>')
        more = len(t["columns"]) - len(cols)
        parts.append(f'<text x="{x + 36}" y="{y + h - 8}" class="erd-more">{"+ " + str(more) + " more columns" if more else t["grain"][:38]}</text>')
        parts.append("</g>")

    style = ("<style>.erd-title{font:600 13px system-ui,sans-serif;fill:#fff}.erd-col{font:12px ui-monospace,Menlo,monospace;fill:#0f172a}"
             ".erd-tag{font:600 10px system-ui,sans-serif;fill:#64748b}.erd-more{font:italic 11px system-ui,sans-serif;fill:#64748b}"
             ".erd-edge{fill:none;stroke-width:1.4;opacity:.75}</style>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
            f'aria-label="Star schema: three fact tables joined to six conformed dimensions">{style}'
            f'<rect width="100%" height="100%" fill="#f8fafc" />{"".join(edges)}{"".join(parts)}</svg>')
