# ruff: noqa: E501  (embedded CSS/JS strings read better unwrapped)
"""The equity strip chart and readout column of the live dashboard (ALG-103).

A recorder-style trace: graph-paper background, a dashed line at the starting
equity, a ringed pen dot on the latest bar, and a lane under the plot marking
the bars that traded ("4 buys"). The readout column beside it holds the numbers
that matter (equity, change, invested, cash, fills, bars); what each means is
behind an (i) or a hover label. Rendered client-side from the payload's
``series`` so a poll redraws it in place. Needs ``esc``/``money``/``info``/
``labelTip`` from the page script, which loads first.
"""

from __future__ import annotations

CHART_CSS = """
.overview { display: flex; flex-wrap: wrap; gap: 16px; align-items: stretch; margin-bottom: 16px; }
.overview > .panel { margin-bottom: 0; }
.overview .plot { flex: 3 1 680px; min-width: 0; }
.overview .readout { flex: 1 1 280px; min-width: 0; display: flex; flex-direction: column; gap: 14px; }
.panel-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; }
.panel-head h2 { margin: 0; display: flex; align-items: center; gap: 8px; }
.stamp { font-size: 0.78rem; color: var(--muted); font-family: "Martian Mono", ui-monospace, monospace; }
.scrollx { overflow-x: auto; }
.strip { width: 100%; min-width: 600px; height: auto; display: block; }
.strip .gm { stroke: var(--grid-minor); }
.strip .gc { stroke: var(--grid-major); }
.strip .plotbox { fill: none; stroke: var(--ink); stroke-width: 1.5; }
.strip .start { stroke: var(--ink); stroke-width: 1.2; stroke-dasharray: 5 4; }
.strip .trace { fill: none; stroke: var(--pen); stroke-width: 3; stroke-linejoin: round; stroke-linecap: round; }
.strip .restart line { stroke: var(--warn); stroke-width: 2; stroke-dasharray: 3 3; }
.strip .restart path { fill: var(--warn); }
.strip .pen { fill: var(--panel); stroke: var(--pen); stroke-width: 3; }
.strip text { fill: var(--muted); font-size: 11px; font-family: "Martian Mono", ui-monospace, monospace; }
.strip text.lane { fill: var(--ink); }
.strip .laneTick { stroke: var(--ink); stroke-width: 2; }
.big { font: 600 1.9rem "Martian Mono", ui-monospace, monospace; letter-spacing: -0.03em; }
.delta { font: 600 0.78rem "Martian Mono", ui-monospace, monospace; }
.delta.up { color: var(--buy); }
.delta.down { color: var(--warn); }
.rows { display: flex; flex-direction: column; gap: 10px; border-top: 1px solid var(--border); padding-top: 12px; }
.row { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.row .k { color: var(--muted); font-size: 0.9rem; }
.row .v { font: 500 0.9rem "Martian Mono", ui-monospace, monospace; }
"""

CHART_JS = r"""
function niceAxis(lo, hi, want) {
  if (hi - lo < 1e-9) { var pad = Math.max(Math.abs(hi) * 0.0005, 0.5); lo -= pad; hi += pad; }
  var raw = (hi - lo) / want, mag = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10));
  var step = mag;
  var mults = [1, 2, 5, 10];
  for (var i = 0; i < mults.length; i++) { step = mults[i] * mag; if (step >= raw) { break; } }
  var first = Math.floor(lo / step) * step, last = Math.ceil(hi / step) * step, ticks = [];
  for (var t = first; t <= last + step / 2; t += step) { ticks.push(t); }
  return {lo: first, hi: last, step: step, ticks: ticks};
}
function tickText(v, step) {
  var d = step >= 1 ? 0 : 2;
  return Number(v).toLocaleString(undefined, {minimumFractionDigits: d, maximumFractionDigits: d});
}
function hhmm(ts) { var m = /(\d{2}):(\d{2})/.exec(String(ts)); return m ? m[1] + ":" + m[2] : ""; }
function plural(n, one, many) { return n + " " + (n === 1 ? one : many); }
function laneText(p) {
  var parts = [];
  if (p.buys) { parts.push(plural(p.buys, "buy", "buys")); }
  if (p.sells) { parts.push(plural(p.sells, "sell", "sells")); }
  return parts.join(" ");
}
function stripChart(series, marks) {
  var n = series.length, W = 860, X0 = 70, X1 = 840, Y0 = 20, Y1 = 260;
  var eq = series.map(function (p) { return p.equity; });
  var lo = Math.min.apply(null, eq), hi = Math.max.apply(null, eq);
  var ax = niceAxis(lo, hi, 4);
  function xOf(i) { return n < 2 ? X1 : X0 + i * (X1 - X0) / (n - 1); }
  function yOf(v) { return Y1 - (v - ax.lo) / (ax.hi - ax.lo) * (Y1 - Y0); }
  var pts = eq.map(function (v, i) { return xOf(i).toFixed(1) + "," + yOf(v).toFixed(1); }).join(" ");
  var summary = "Equity went from " + money(eq[0]) + " to " + money(eq[n - 1]) + " over " +
    plural(n, "bar", "bars") + ".";
  var svg = '<svg class="strip" viewBox="0 0 860 334" role="img" aria-label="' + esc(summary) + '">' +
    '<defs><pattern id="mm" width="10" height="10" patternUnits="userSpaceOnUse"><path class="gm" d="M10 0H0V10" fill="none" stroke-width="1"/></pattern>' +
    '<pattern id="cm" width="50" height="50" patternUnits="userSpaceOnUse"><rect width="50" height="50" fill="url(#mm)"/><path class="gc" d="M50 0H0V50" fill="none" stroke-width="1"/></pattern></defs>' +
    '<rect x="' + X0 + '" y="' + Y0 + '" width="' + (X1 - X0) + '" height="' + (Y1 - Y0) + '" fill="url(#cm)"/>' +
    '<rect class="plotbox" x="' + X0 + '" y="' + Y0 + '" width="' + (X1 - X0) + '" height="' + (Y1 - Y0) + '"/>';
  ax.ticks.forEach(function (t) {
    svg += '<text x="' + (X0 - 8) + '" y="' + (yOf(t) + 4).toFixed(1) + '" text-anchor="end">' + esc(tickText(t, ax.step)) + "</text>";
  });
  svg += '<line class="start" x1="' + X0 + '" x2="' + X1 + '" y1="' + yOf(eq[0]).toFixed(1) + '" y2="' + yOf(eq[0]).toFixed(1) + '"/>' +
    '<polyline class="trace" points="' + pts + '"/>' +
    '<circle class="pen" cx="' + xOf(n - 1).toFixed(1) + '" cy="' + yOf(eq[n - 1]).toFixed(1) + '" r="7"/>' +
    '<text x="' + X0 + '" y="276" text-anchor="start">' + esc(series[0].ts) + "</text>" +
    '<text x="' + X1 + '" y="276" text-anchor="end">' + esc(series[n - 1].ts) + "</text>";
  (marks || []).forEach(function (m) {
    if (m.index < 0 || m.index >= n) { return; }
    var x = xOf(m.index).toFixed(1);
    svg += '<g class="restart"><title>Restarted ' + esc(hhmm(m.ts)) + " UTC</title>" +
      '<line x1="' + x + '" x2="' + x + '" y1="' + Y0 + '" y2="' + Y1 + '"/>' +
      '<path d="M' + (x - 6) + "," + (Y0 - 1) + " L" + (+x + 6) + "," + (Y0 - 1) + " L" + x + "," + (Y0 + 10) + 'Z"/></g>';
  });
  var lastLabel = -1000;
  series.forEach(function (p, i) {
    if (!p.buys && !p.sells) { return; }
    var x = xOf(i);
    svg += '<line class="laneTick" x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="282" y2="292"/>';
    if (x - lastLabel >= 78) {
      lastLabel = x;
      svg += '<text class="lane" x="' + x.toFixed(1) + '" y="308" text-anchor="middle">' + esc(laneText(p)) + "</text>" +
        '<text x="' + x.toFixed(1) + '" y="324" text-anchor="middle" font-size="10">' + esc(hhmm(p.ts)) + "</text>";
    }
  });
  return svg + "</svg>";
}
function renderOverview(data) {
  var st = data.state, series = data.series || [];
  var asOf = st && st.ts ? String(st.ts).slice(11, 16) + " UTC" : "";
  var chart = series.length
    ? '<div class="scrollx">' + stripChart(series, data.restart_marks) + "</div>"
    : '<p class="muted">No completed bars yet.</p>';
  var plot = '<section class="panel plot"><div class="panel-head"><h2>Equity ' +
    info("the equity chart", "Dashed line is where the session began. The ringed dot is the latest bar; older bars scroll left. Ticks under the plot mark bars that traded; a dashed amber line marks a restart.") +
    '</h2><span class="stamp">' + esc(asOf) + "</span></div>" + chart + "</section>";
  var equity = st ? st.equity : null;
  var first = series.length ? series[0].equity : null;
  var delta = "";
  if (equity !== null && first !== null && series.length > 1) {
    var d = equity - first, up = d >= 0;
    delta = '<span class="delta ' + (up ? "up" : "down") + '">' + (up ? "▲ " : "▼ ") +
      esc(money(Math.abs(d))) + " · " + esc(pct(Math.abs(d) / first, 2)) + "</span>";
  }
  var dv = data.divergence;
  var fills = dv
    ? dv.filled_count + " of " + dv.row_count
    : String(series.reduce(function (a, p) { return a + p.buys + p.sells; }, 0));
  var rows = [
    ["Invested", st ? pct(st.exposure) : "n/a", "Share of equity held in positions."],
    ["Cash", st ? money(st.cash) : "n/a", "Uninvested balance on the paper account."],
    ["Fills", fills, "Orders filled out of orders sent. Rejected and cancelled orders count against it."],
    ["Bars", String(data.bars || 0), "Bars the session has traded on." +
      (data.primed_bars ? " " + data.primed_bars + " earlier bars were read as history only, with no orders." : "")]
  ].map(function (r) {
    return '<div class="row"><span class="k">' + labelTip(r[0], r[2]) + '</span><span class="v">' + esc(r[1]) + "</span></div>";
  }).join("");
  var readout = '<section class="panel readout"><div><div class="eng muted">Equity</div><div class="big">' +
    esc(equity === null ? "n/a" : money(equity)) + "</div>" + delta + '</div><div class="rows">' + rows + "</div></section>";
  return '<div class="overview">' + plot + readout + "</div>";
}
"""
