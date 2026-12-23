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
.pair { display: flex; flex-wrap: wrap; gap: 16px; align-items: stretch; margin-bottom: 16px; }
.pair > .panel { flex: 1 1 360px; min-width: 0; margin-bottom: 0; }
.hold { display: flex; flex-direction: column; gap: 4px; margin-bottom: 12px; }
.hold-top { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.hold-sym { font-weight: 700; }
.hold-meta { font: 0.75rem "Martian Mono", ui-monospace, monospace; color: var(--muted); }
.hold-meta b { color: var(--ink); }
.track { height: 14px; background: var(--grid-minor); border: 1px solid var(--line); position: relative; }
.fillbar { position: absolute; left: 0; top: 0; bottom: 0; background: var(--ink); }
.slip { width: 100%; height: auto; display: block; }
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
    body = slipPlot(fills, d.mean_modelled_slippage_bps);
  }
  return '<section class="panel"><div class="panel-head"><h2>Slippage ' + info("slippage", tip) + "</h2>" + stat + "</div>" + body + "</section>";
}
"""
