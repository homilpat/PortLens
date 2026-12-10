"""Draws the committed Relate store (a copy of data/synthetic/portlens.rl) from Cypher query results, rendered locally only.
Usage: python scripts/draw_graph.py [model:PL-CR01]   (needs Playwright with Chrome; nothing is fetched from the network)
Out: docs/relate-graph-full.png (every node and relationship) and docs/relate-graph-<model>.png (one model)."""
import html, shutil, sys, tempfile
import numpy as np
from playwright.sync_api import sync_playwright
sys.path.insert(0, ".")
from core.graph import repository as repo

COL = {"Sign": "#f2a65a", "ObservationKey": "#6cc4a1", "Part": "#9aa5b1", "Cause": "#e85d75", "Procedure": "#8f7ee8",
       "Tool": "#7d8b99", "Component": "#4aa3df", "FaultCode": "#f5d547", "SourceSection": "#c08bd6",
       "DiagnosticCondition": "#58c7d6", "EvidenceType": "#3ddc97", "Inspection": "#b5e48c", "Equipment": "#ffffff",
       "EquipmentModel": "#ff8fab", "ManualVersion": "#d9a0ff"}
tmp = tempfile.mkdtemp(); shutil.copy("data/synthetic/portlens.rl", tmp + "/g.rl")
db = repo.GraphDB(tmp + "/g.rl")
try:
    NODES_Q = "MATCH (n) RETURN elementId(n) AS e, labels(n)[0] AS l, properties(n) AS p"
    EDGES_Q = "MATCH (a)-[r]->(b) RETURN elementId(a) AS a, type(r) AS t, elementId(b) AS b"
    nodes = {r["e"]: r for r in db.query(NODES_Q)}
    edges = db.query(EDGES_Q)
finally:
    db.close()


def name(p):
    for k in ("title", "name", "code", "label", "text", "model", "id"):
        if p.get(k):
            return str(p[k])
    return ""


def layout(ids, es, iters, seed=7):
    n = len(ids); ix = {e: i for i, e in enumerate(ids)}
    rng = np.random.default_rng(seed); pos = rng.uniform(-1, 1, (n, 2))
    E = np.array([(ix[a], ix[b]) for a, b in es]) if es else np.zeros((0, 2), int)
    k = 1.6 / np.sqrt(n); t = 0.12
    for _ in range(iters):
        d = pos[:, None, :] - pos[None, :, :]; dist = np.sqrt((d ** 2).sum(-1)) + 1e-4
        disp = (d / dist[..., None] * (k * k / dist)[..., None]).sum(1)
        if len(E):
            de = pos[E[:, 0]] - pos[E[:, 1]]; dl = np.sqrt((de ** 2).sum(-1)) + 1e-4
            f = de / dl[:, None] * (dl * dl / k)[:, None]
            np.add.at(disp, E[:, 0], -f); np.add.at(disp, E[:, 1], f)
        disp -= pos * 0.02 * n ** 0.5 * k            # gentle pull to the centre keeps parts together
        ln = np.sqrt((disp ** 2).sum(-1)) + 1e-9
        pos += disp / ln[:, None] * np.minimum(ln, t)[:, None]; t *= 0.985
    return {e: pos[i] for e, i in ix.items()}


def svg(ids, es, title, sub, footer, labelled, W=1800, H=1200):
    big = len(ids) > 400
    pos = layout(ids, [(a, b) for a, _, b in es], 260 if big else 400)
    P = np.array(list(pos.values())); lo, hi = P.min(0), P.max(0)
    top, pad = 150, 70
    sx = lambda v: pad + (v[0] - lo[0]) / (hi[0] - lo[0]) * (W - 2 * pad - (260 if big else 480))  # noqa: E731
    sy = lambda v: top + (v[1] - lo[1]) / (hi[1] - lo[1]) * (H - top - 110)       # noqa: E731
    deg = {}
    for a, _, b in es:
        deg[a] = deg.get(a, 0) + 1; deg[b] = deg.get(b, 0) + 1
    big = len(ids) > 400
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' style='background:#0e1621;font-family:Segoe UI,Malgun Gothic,sans-serif'>",
           f"<text x='{pad}' y='62' fill='#fff' font-size='34' font-weight='700'>{html.escape(title)}</text>",
           f"<text x='{pad}' y='100' fill='#9fb3c8' font-size='18'>{html.escape(sub)}</text>"]
    for a, _, b in es:
        out.append(f"<line x1='{sx(pos[a]):.1f}' y1='{sy(pos[a]):.1f}' x2='{sx(pos[b]):.1f}' y2='{sy(pos[b]):.1f}' "
                   f"stroke='#5b7088' stroke-opacity='{0.22 if big else 0.55}' stroke-width='{0.6 if big else 1.2}'/>")
    for e in ids:
        l = nodes[e]["l"]; r = (2.2 + min(deg.get(e, 0), 40) ** 0.5 * 1.1) if big else (5 + min(deg.get(e, 0), 20) ** 0.5 * 2)
        out.append(f"<circle cx='{sx(pos[e]):.1f}' cy='{sy(pos[e]):.1f}' r='{r:.1f}' fill='{COL.get(l, '#ccc')}' "
                   f"stroke='#0e1621' stroke-width='{0.5 if big else 1.2}'/>")
    for e in ids:
        if nodes[e]["l"] in labelled:
            t = name(nodes[e]["p"]); t = t if len(t) <= 34 else t[:32] + "…"
            out.append(f"<text x='{sx(pos[e]) + 9:.1f}' y='{sy(pos[e]) + 4:.1f}' fill='#e6edf3' font-size='12.5'>{html.escape(t)}</text>")
    counts = {}
    for e in ids:
        counts[nodes[e]["l"]] = counts.get(nodes[e]["l"], 0) + 1
    y = top
    out.append(f"<text x='{W - 250}' y='{y}' fill='#9fb3c8' font-size='15' font-weight='700'>NODE LABELS</text>")
    for l, c in sorted(counts.items(), key=lambda x: -x[1]):
        y += 26
        out.append(f"<circle cx='{W - 242}' cy='{y - 5}' r='7' fill='{COL.get(l, '#ccc')}'/>"
                   f"<text x='{W - 226}' y='{y}' fill='#e6edf3' font-size='15'>{l} <tspan fill='#7f93a8'>{c}</tspan></text>")
    out.append(f"<text x='{pad}' y='{H - 40}' fill='#7f93a8' font-size='15' font-family='Consolas,monospace'>{html.escape(footer)}</text>")
    return "\n".join(out) + "</svg>"


def png(svg_text, path, W=1800, H=1200):
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome"); pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
        pg.route("**/*", lambda r: r.abort())
        pg.set_content(f"<html><body style='margin:0'>{svg_text}</body></html>")
        pg.locator("svg").screenshot(path=path); b.close()


# 1. the whole store
ids = list(nodes)
es = [(r["a"], r["t"], r["b"]) for r in edges]
png(svg(ids, es, "PortLens knowledge graph in Relate (actual store)",
        f"data/synthetic/portlens.rl, one embedded file: {len(ids):,} nodes, {len(es):,} relationships, "
        f"{len({nodes[e]['l'] for e in ids})} node labels, {len({t for _, t, _ in es})} relationship types",
        "Drawn from:  " + NODES_Q + "   |   " + EDGES_Q, {"EquipmentModel", "FaultCode"}),
    "docs/relate-graph-full.png")

# 2. one equipment model: its fault codes, causes and everything the causes connect to
model = sys.argv[1] if len(sys.argv) > 1 else "model:PL-CR01"
mid = next(e for e, r in nodes.items() if r["p"].get("id") == model)
out_of = {}
for a, t, b in es:
    out_of.setdefault(a, []).append((t, b)); out_of.setdefault(b, []).append((t, a))
keep = {mid}
faults = {b for t, b in out_of.get(mid, []) if t in ("HAS_FAULT", "INSTANCE_OF")}
keep |= faults
causes = {b for f in faults for t, b in out_of.get(f, []) if t == "POSSIBLE_CAUSE"}
keep |= causes
for c in causes:
    keep |= {b for t, b in out_of.get(c, []) if t in ("AFFECTS", "SHOWS", "HAS_PROCEDURE", "NEEDS_NORMAL", "CAN_LEAD_TO")}
sub_es = [(a, t, b) for a, t, b in es if a in keep and b in keep]
short = model.split(":")[-1]
png(svg(sorted(keep), sub_es, f"Equipment model {short} in the Relate graph (actual store)",
        f"{len(keep)} nodes, {len(sub_es)} relationships: fault codes -> causes -> signs, parts, readings, repair procedures",
        f"MATCH (m:EquipmentModel {{id:'{model}'}})-[:HAS_FAULT]->(f)-[:POSSIBLE_CAUSE]->(c)-[r:AFFECTS|SHOWS|HAS_PROCEDURE|NEEDS_NORMAL|CAN_LEAD_TO]-(x)",
        {"EquipmentModel", "FaultCode", "Cause", "Component", "Equipment"}),
    f"docs/relate-graph-{short}.png")
print("nodes", len(ids), "edges", len(es), "| model subgraph", len(keep), len(sub_es))
