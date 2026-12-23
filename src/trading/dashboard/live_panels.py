# ruff: noqa: E501  (embedded CSS/JS strings read better unwrapped)
"""Holdings bars and the slippage dot plot of the live dashboard (ALG-104).

Holdings: one bar per name, a full bar being a position at the per-name cap
(``--max-position``, read from the launcher's record). Weights are at average
cost: the state file carries no mark price. Slippage: one dot per fill against
the cost model's assumed bps. Both read the payload only; the cap and the model
are never constants here.
"""

from __future__ import annotations

PANELS_CSS = """
.board { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 8px; padding: 12px; background: var(--board); border-radius: 6px; margin-bottom: 16px; }
.lamp { display: flex; flex-direction: column; gap: 6px; padding: 10px 12px; border-radius: 3px; min-height: 74px; }
.lamp.ok { background: var(--ok-bg); color: var(--ok-fg); }
.lamp.watch { background: var(--watch-bg); color: var(--watch-fg); }
.lamp.bad { background: var(--bad-bg); color: var(--bad-fg); }
.lamp.unknown { background: var(--unk-bg); color: var(--unk-fg); }
.lamp-top { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.lamp .eng { display: inline-flex; align-items: center; gap: 6px; }
.lamp .ib { color: inherit; }
.lamp .ib:hover, .lamp .ih.open .ib { background: transparent; box-shadow: 0 0 0 2px currentColor; }
.lamp .ib:hover > span, .lamp .ih.open .ib > span { color: inherit; }
.lamp-detail { font: 0.75rem "Martian Mono", ui-monospace, monospace; }
.scroll { max-height: 340px; overflow: auto; }
.scroll thead th { position: sticky; top: 0; background: var(--panel); }
td.r, th.r { text-align: right; }
td.sym { font-family: Archivo, system-ui, sans-serif; font-weight: 700; }
td.slipc { color: var(--warn); font-weight: 700; }
.tape { display: flex; flex-wrap: wrap; gap: 4px 16px; padding: 8px 0; border-top: 1px solid var(--border); font-size: 0.9rem; }
.tape .t { min-width: 48px; font: 0.78rem "Martian Mono", ui-monospace, monospace; color: var(--muted); }
.tape .x { flex: 1 1 380px; min-width: 0; }
.tape .e { font: 0.78rem "Martian Mono", ui-monospace, monospace; color: var(--muted); }
.pair { display: flex; flex-wrap: wrap; gap: 16px; align-items: stretch; margin-bottom: 16px; }
.pair > .panel { flex: 1 1 360px; min-width: 0; margin-bottom: 0; }
.hold { display: flex; flex-direction: column; gap: 4px; margin-bottom: 12px; }
.hold-top { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.hold-sym { font-weight: 700; }
.hold-meta { font: 0.75rem "Martian Mono", ui-monospace, monospace; color: var(--muted); }
.hold-meta b { color: var(--ink); }
.track { height: 14px; background: var(--grid-minor); border: 1px solid var(--line); position: relative; }
.fillbar { position: absolute; left: 0; top: 0; bottom: 0; background: var(--ink); }
.slip { width: 100%; min-width: 420px; height: auto; display: block; }
.slip text { fill: var(--muted); font-size: 11px; font-family: "Martian Mono", ui-monospace, monospace; }
.slip text.sym { fill: var(--ink); font-family: Archivo, system-ui, sans-serif; font-weight: 700; font-size: 12px; }
.slip .grid { stroke: var(--border); }
.slip .model { stroke: var(--pen); stroke-width: 2.5; }
.slip text.modeltag { fill: var(--pen); font-weight: 700; }
.slip .stem { stroke: var(--warn); stroke-width: 2; }
.slip .dot { fill: var(--warn); }
.slip .zero { stroke: var(--ink); stroke-width: 1; }
.stat { font: 600 0.8rem "Martian Mono", ui-monospace, monospace; color: var(--warn); }
"""

PANELS_JS = r"""
function renderHoldings(data) {
  var st = data.state, meta = data.meta || {};
  var positions = st && st.positions ? st.positions : {};
  var names = Object.keys(positions);
  var equity = st ? st.equity : 0;
  var cap = meta.max_position;
  var rows = names.map(function (sym) {
    var p = positions[sym], w = equity ? (p.qty * p.avg_price) / equity : 0;
    return {sym: sym, qty: p.qty, avg: p.avg_price, w: w};
  });
  var top = Math.max.apply(null, rows.map(function (r) { return r.w; }).concat([0.0001]));
  var scale = cap || top;
  var tip = cap
    ? "A full bar is a position at the " + pct(cap, 0) + " per-name cap. Weights are at average cost, so a position bought on the way down can show above the cap. The state file has no mark price."
    : "Bar length is relative to the largest position. Weights are at average cost; the state file has no mark price.";
  var body = rows.length ? rows.map(function (r) {
    var width = Math.min(100, r.w / scale * 100);
    return '<div class="hold"><div class="hold-top"><span class="hold-sym">' + esc(r.sym) +
      '</span><span class="hold-meta">' + esc(num(r.qty, 4)) + " @ " + esc(num(r.avg, 4)) +
      " · <b>" + esc(pct(r.w, 2)) + '</b></span></div><div class="track"><div class="fillbar" style="width:' + width.toFixed(1) + '%"></div></div></div>';
  }).join("") : '<p class="muted">Flat.</p>';
  return '<section class="panel"><div class="panel-head"><h2>Holdings ' + info("holdings", tip) + "</h2></div>" + body + "</section>";
}
function slipPlot(fills, model) {
  var rows = fills.slice(-12), W = 460, X0 = 80, X1 = 450, ROW = 22, Y0 = 16;
  var vals = rows.map(function (f) { return f.slippage_bps; }).concat([model === null ? 0 : model]);
  var lo = Math.min(0, Math.min.apply(null, vals)), hi = Math.max(10, Math.max.apply(null, vals));
  lo = Math.floor(lo / 10) * 10; hi = Math.ceil(hi / 10) * 10;
  function xOf(v) { return X0 + (v - lo) / (hi - lo) * (X1 - X0); }
  var H = Y0 + rows.length * ROW + 34;
  var summary = rows.length + " fills, " + rows.map(function (f) { return f.symbol + " " + num(f.slippage_bps, 1); }).join(", ") + " bps.";
  var svg = '<svg class="slip" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(summary) + '">';
  for (var t = lo; t <= hi; t += 10) {
    svg += '<line class="grid" x1="' + xOf(t) + '" x2="' + xOf(t) + '" y1="' + (Y0 - 6) + '" y2="' + (H - 28) + '"/>' +
      '<text x="' + xOf(t) + '" y="' + (H - 12) + '" text-anchor="middle">' + t + "</text>";
  }
  if (lo < 0) { svg += '<line class="zero" x1="' + xOf(0) + '" x2="' + xOf(0) + '" y1="' + (Y0 - 6) + '" y2="' + (H - 28) + '"/>'; }
  if (model !== null) {
    svg += '<line class="model" x1="' + xOf(model) + '" x2="' + xOf(model) + '" y1="' + (Y0 - 10) + '" y2="' + (H - 28) + '"/>' +
      '<text class="modeltag" x="' + (xOf(model) + 4) + '" y="9">model ' + num(model, 0) + "</text>";
  }
  rows.forEach(function (f, i) {
    var y = Y0 + 8 + i * ROW, x = xOf(f.slippage_bps);
    svg += '<text class="sym" x="' + (X0 - 8) + '" y="' + (y + 4) + '" text-anchor="end">' + esc(String(f.symbol).split("/")[0]) + "</text>" +
      '<line class="stem" x1="' + (model === null ? xOf(0) : xOf(model)) + '" x2="' + x + '" y1="' + y + '" y2="' + y + '"/>' +
      '<circle class="dot" cx="' + x + '" cy="' + y + '" r="6"/>';
  });
  return svg + "</svg>";
}
function renderSlippage(data) {
  var fills = (data.fills || []).filter(function (f) { return f.slippage_bps !== null && f.slippage_bps !== undefined; });
  var d = data.divergence;
  var tip = "Each dot is one fill's realised cost against the price when the order was sent. The blue line is what the cost model assumes. The venue fee is taken in quantity, so commission reads 0 and the true cost is higher.";
  var stat = d && d.mean_realized_slippage_bps !== null ? '<span class="stat">mean ' + esc(num(d.mean_realized_slippage_bps, 1)) + " bps</span>" : "";
  var body;
  if (!d) {
    body = '<p class="muted">Not tracked.</p>';
    tip = "Start the session with --divergence to compare fills against the cost model.";
  } else if (!fills.length) {
    body = '<p class="muted">No fills yet.</p>';
  } else {
    body = '<div class="scrollx">' + slipPlot(fills, d.mean_modelled_slippage_bps) + "</div>";
  }
  return '<section class="panel"><div class="panel-head"><h2>Slippage ' + info("slippage", tip) + "</h2>" + stat + "</div>" + body + "</section>";
}
"""

PANELS_JS += r"""
function renderFills(data) {
  var fills = (data.fills || []).slice().reverse();
  var tip = "Quote is the price when the order was sent. Slip is the fill price against it, in basis points; positive costs money.";
  var body;
  if (!data.divergence) {
    body = '<p class="muted">Not tracked.</p>';
    tip = "Start the session with --divergence to list fills with their slippage.";
  } else if (!fills.length) {
    body = '<p class="muted">No fills yet.</p>';
  } else {
    var rows = fills.map(function (f) {
      var filled = f.outcome === "filled";
      return '<tr><td>' + esc(hhmm(f.ts || "")) + '</td><td class="sym">' + esc(f.symbol) + "</td><td>" +
        esc(f.side === "buy" ? "Buy" : f.side === "sell" ? "Sell" : f.side) + '</td><td class="r">' +
        esc(filled ? num(f.qty, 4) : "") + '</td><td class="r">' + esc(filled ? num(f.price, 4) : f.outcome) +
        '</td><td class="r">' + esc(num(f.quote, 4)) + '</td><td class="r slipc">' +
        esc(filled && f.slippage_bps !== null ? num(f.slippage_bps, 1) : "") + "</td></tr>";
    }).join("");
    body = '<div class="table-wrap scroll"><table><thead><tr><th>Time</th><th>Symbol</th><th>Side</th>' +
      '<th class="r">Qty</th><th class="r">Fill</th><th class="r">Quote</th><th class="r">Slip bps</th></tr></thead><tbody>' +
      rows + "</tbody></table></div>";
  }
  return '<section class="panel"><div class="panel-head"><h2>Fills ' + info("fills", tip) + "</h2></div>" + body + "</section>";
}
function renderDecisions(data) {
  var items = data.decisions || [];
  var body = items.length ? '<div class="scroll">' + items.map(function (d) {
    return '<div class="tape"><span class="t">' + esc(hhmm(d.ts)) + '</span><span class="x">' + esc(d.text) +
      '</span><span class="e">' + esc(money(d.equity)) + " · " + esc(pct(d.exposure)) + "</span></div>";
  }).join("") + "</div>" : '<p class="muted">No bars yet.</p>';
  return '<section class="panel"><div class="panel-head"><h2>Decisions ' +
    info("decisions", "Newest first. Clamps and rejections are always shown.") + "</h2></div>" + body + "</section>";
}
"""

PANELS_JS += r"""
var LAMP_GLYPH = {ok: "●", watch: "▲", bad: "■", unknown: "◐"};
function renderLamps(data) {
  var lamps = data.lamps || [];
  if (!lamps.length) { return ""; }
  return '<div class="board">' + lamps.map(function (l) {
    return '<div class="lamp ' + esc(l.level) + '"><div class="lamp-top"><span class="eng">' +
      esc(l.name) + " " + info(l.name, l.tip) + '</span><span class="eng">' +
      LAMP_GLYPH[l.level] + " " + esc(l.state) + '</span></div><span class="lamp-detail">' +
      esc(l.detail) + "</span></div>";
  }).join("") + "</div>";
}
"""
