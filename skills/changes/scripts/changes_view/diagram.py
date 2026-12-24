"""Draws cards and lines as SVG."""
import textwrap
from html import escape

W, H, GAP_X, GAP_Y, PAD = 224, 98, 84, 20, 16


def wrap(text, width, lines):
    rows = textwrap.wrap(text, width) or [""]
    if len(rows) > lines:
        rows = rows[:lines]
        rows[-1] = rows[-1][:width - 1].rstrip() + "…"
    return rows


def layers(keys, edges):
    """Column per card (longest path) and the edges that close a cycle."""
    out = {k: [b for a, b in edges if a == k] for k in keys}
    state, back, order = {}, set(), []

    def visit(n):
        state[n] = 1
        for m in out[n]:
            if state.get(m) == 1:
                back.add((n, m))
            elif m not in state:
                visit(m)
        state[n] = 2
        order.append(n)

    for k in keys:
        if k not in state:
            visit(k)
    level = dict.fromkeys(keys, 0)
    for n in reversed(order):
        for m in out[n]:
            if (n, m) not in back:
                level[m] = max(level[m], level[n] + 1)
    return level, back


def elbow(points):
    d = f"M{points[0][0]:.0f} {points[0][1]:.0f}"
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if abs(y1 - y2) < 2:
            d += f"H{x2:.0f}"
            continue
        mid, r = (x1 + x2) / 2, min(10, abs(y2 - y1) / 2)
        s = 1 if y2 > y1 else -1
        d += (f"H{mid - r:.0f}Q{mid:.0f} {y1:.0f} {mid:.0f} {y1 + s * r:.0f}V{y2 - s * r:.0f}"
              f"Q{mid:.0f} {y2:.0f} {mid + r:.0f} {y2:.0f}H{x2:.0f}")
    return d


def cards(items, edges, label="Module map"):
    """items: {key, title, lines, badge, attrs, css}. Cards without lines form a grid below."""
    edges = [e for e in dict.fromkeys(edges) if e[0] != e[1]]
    linked = {k for e in edges for k in e}
    keys = [c["key"] for c in items if c["key"] in linked]
    level, back = layers(keys, edges)
    rows = [[] for _ in range(max(level.values(), default=-1) + 1)]
    for k in keys:
        rows[level[k]].append(k)
    routes, before = [], {}
    for n, (a, b) in enumerate(edges):
        if (a, b) in back:
            a, b = b, a
        via = [(n, lv) for lv in range(level[a] + 1, level[b])]
        for point in via:
            rows[point[1]].append(point)
        route = [a, *via, b]
        routes.append(route)
        for p, q in zip(route, route[1:]):
            before.setdefault(q, []).append(p)
    for left, row in zip(rows, rows[1:]):
        spot = {k: i for i, k in enumerate(left)}
        row.sort(key=lambda k: sum(spot[p] for p in before.get(k, []) if p in spot) / max(1, len(before.get(k, []))))

    heights = [sum((H if isinstance(k, str) else 14) + GAP_Y for k in row) for row in rows]
    tall, pos = max(heights, default=0), {}
    for lv, row in enumerate(rows):
        y = PAD + (tall - heights[lv]) / 2
        for k in row:
            h = H if isinstance(k, str) else 14
            pos[k] = (PAD + lv * (W + GAP_X), y + h / 2)
            y += h + GAP_Y
    columns = max(len(rows), min(4, len(items)))
    single = [c["key"] for c in items if c["key"] not in linked]
    step = (columns * (W + GAP_X) - GAP_X + GAP_Y) // (W + GAP_Y) or 1
    for i, k in enumerate(single):
        pos[k] = (PAD + i % step * (W + GAP_Y), PAD + tall + (12 if tall else 0) + i // step * (H + GAP_Y) + H / 2)
    width = max(x for x, _ in pos.values()) + W + PAD
    height = max(y for _, y in pos.values()) + H / 2 + PAD

    lines = []
    for route, edge in zip(routes, edges):
        points = []
        for k in route:
            x, y = pos[k]
            points += [(x + W, y)] if k == route[0] else [(x, y)] if k == route[-1] else [(x, y), (x + W, y)]
        css = "line back" if edge in back else "line"
        (x1, y1), (x2, y2) = points[0], points[-1]
        lines.append(f'<path class="{css}" data-a="{escape(edge[0])}" data-b="{escape(edge[1])}" d="{elbow(points)}"/>'
                     f'<circle cx="{x1:.0f}" cy="{y1:.0f}" r="3"/><circle cx="{x2:.0f}" cy="{y2:.0f}" r="3"/>')
    boxes = []
    for c in items:
        x, y = pos[c["key"]]
        top = y - H / 2
        body = f'<text class="ct" x="{x + 14:.0f}" y="{top + 25:.0f}">{escape(wrap(c["title"], 24, 1)[0])}</text>'
        for i, text in enumerate(c["lines"][:2]):
            body += f'<text class="cs" x="{x + 14:.0f}" y="{top + 45 + i * 15:.0f}">{escape(text)}</text>'
        if c["badge"]:
            body += f'<text class="cb" x="{x + W - 12:.0f}" y="{top + H - 10:.0f}">{escape(c["badge"])}</text>'
        boxes.append(f'<g class="card {c["css"]}" data-key="{escape(c["key"])}" {c["attrs"]}><title>{escape(c["title"])}</title>'
                     f'<rect x="{x:.0f}" y="{top:.0f}" width="{W}" height="{H}" rx="12"/>{body}</g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" role="group" aria-label="{escape(label)}" width="{width:.0f}" '
            f'height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}">{"".join(lines + boxes)}</svg>')


def idea_tree(goal, ideas):
    """Goal on the left, ideas in the middle, work done on the right. ideas: {title, css, status, href, parts}"""
    row, w0, w1, w2 = 62, 230, 340, 190
    x1, x2 = w0 + 70, w0 + 70 + w1 + 60
    height = max(1, len(ideas)) * row + 8
    mid = height / 2
    out = []
    for i, idea in enumerate(ideas):
        y = i * row + row / 2 + 4
        out.append(f'<path class="line" d="{elbow([(w0, mid), (x1, y)])}"/>')
        if idea["parts"]:
            out.append(f'<path class="line" d="M{x1 + w1} {y:.0f}H{x2}"/>'
                       f'<text class="cs" x="{x2 + 10}" y="{y + 4:.0f}">{escape(idea["parts"])}</text>')
        text = wrap(idea["title"], 42, 1)[0]
        out.append(f'<a href="#{idea["href"]}"><g class="idea {idea["css"]}"><title>{escape(idea["title"])}</title>'
                   f'<rect x="{x1}" y="{y - 24:.0f}" width="{w1}" height="48" rx="10"/>'
                   f'<text class="ct" x="{x1 + 14}" y="{y - 3:.0f}">{escape(text)}</text>'
                   f'<text class="cb" x="{x1 + 14}" y="{y + 14:.0f}">{escape(idea["status"])}</text></g></a>')
    rows = wrap(goal, 26, 3)
    top = mid - (len(rows) - 1) * 9 + 5
    out.append(f'<g class="goal"><rect x="1" y="{mid - 32:.0f}" width="{w0}" height="64" rx="12"/>' + "".join(
        f'<text x="{w0 / 2:.0f}" y="{top + i * 18:.0f}">{escape(t)}</text>' for i, t in enumerate(rows)) + "</g>")
    height = max(height, 72)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" role="group" aria-label="Idea tree" width="{x2 + w2}" height="{height}" '
            f'viewBox="0 {min(0, mid - 36):.0f} {x2 + w2} {height}">{"".join(out)}</svg>')
