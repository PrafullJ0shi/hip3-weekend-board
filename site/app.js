(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  var D = {};   // loaded data
  var $ = function (s) { return document.querySelector(s); };

  // ---------- formatting
  function num(x) { return x !== null && x !== undefined && !isNaN(x); }
  function pct(x, d) { if (!num(x)) return "\u2014"; d = d === undefined ? 2 : d; var s = x.toFixed(d); return (x > 0 ? "+" : "") + s + "%"; }
  function pctu(x, d) { if (!num(x)) return "\u2014"; return x.toFixed(d === undefined ? 2 : d) + "%"; }
  function pp(x, d) { if (!num(x)) return "\u2014"; d = d === undefined ? 2 : d; return (x > 0 ? "+" : "") + x.toFixed(d); }
  function usd(x) { if (!num(x)) return "\u2014"; var a = Math.abs(x), sg = x < 0 ? "-" : ""; if (a >= 1e9) return sg + "$" + (a / 1e9).toFixed(2) + "B"; if (a >= 1e6) return sg + "$" + (a / 1e6).toFixed(1) + "M"; if (a >= 1e3) return sg + "$" + (a / 1e3).toFixed(0) + "K"; return sg + "$" + a.toFixed(0); }
  function px(x) { if (!num(x)) return "\u2014"; return x >= 100 ? x.toFixed(2) : x >= 1 ? x.toFixed(3) : x.toFixed(4); }
  function dlabel(w) { var d = new Date(w + "T00:00:00Z"); var s = new Date(d.getTime() + 864e5), m = new Date(d.getTime() + 3 * 864e5); var f = function (t) { return t.getUTCDate() + " " + ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][t.getUTCMonth()]; }; var sp = f(s).split(" "), mp = f(m).split(" "); return sp[1] === mp[1] ? sp[0] + "\u2013" + mp[0] + " " + mp[1] : f(s) + "\u2013" + f(m); }
  function dshort(w) { var d = new Date(w + "T00:00:00Z"); var s = new Date(d.getTime() + 864e5); return s.getUTCDate() + " " + ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][s.getUTCMonth()]; }
  function el(tag, attrs, text) { var e = document.createElementNS(NS, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); if (text !== undefined) e.textContent = text; return e; }
  function h(tag, html, cls) { var e = document.createElement(tag); if (cls) e.className = cls; e.innerHTML = html; return e; }
  function median(a) { a = a.slice().sort(function (x, y) { return x - y; }); var n = a.length; if (!n) return NaN; return n % 2 ? a[(n - 1) / 2] : (a[n / 2 - 1] + a[n / 2]) / 2; }
  function mk(c) { var p = c.split(":"); return '<span class="mk">' + p[1] + '</span> <span class="dim">' + p[0] + '</span>'; }

  // ---------- load
  var files = ["meta", "rows", "weekends", "analysis", "verify", "markets"];
  Promise.all(files.map(function (f) { return fetch("data/" + f + ".json").then(function (r) { return r.json(); }); }))
    .then(function (v) { files.forEach(function (f, i) { D[f] = v[i]; }); render(); })
    .catch(function (e) { $("#lede").textContent = "The data files could not be loaded: " + e; });

  function render() {
    $("#oifloor").textContent = usd(D.meta.oi_floor_usd);
    $("#built").textContent = "Built " + D.meta.built_utc.replace("T", " ").replace("Z", " UTC") + ". " + D.meta.n_rows + " market-weekend rows, " + D.weekends.length + " weekends, " + D.meta.n_universe_markets + " markets.";
    lede(); board(); history(); tests(); herd(); verify(); limits();
    fetch("diagram-pipeline.svg").then(function (r) { return r.text(); }).then(function (t) { $("#fig-pipe").innerHTML = t; });
  }

  function lede() {
    var ws = D.weekends.filter(function (w) { return !w.holiday; });
    var w = ws[ws.length - 1];
    if (!w) return;
    $("#lede").innerHTML = "Over the " + dlabel(w.weekend) + " weekend the median reopen gap across " + w.n + " US stock perpetuals was " + pctu(w.median_abs_gap) + ", and the widest weekend range was " + pctu(w.widest_range.pct) + " on " + w.widest_range.coin.split(":")[1] + ".";
  }

  // ---------- 1. latest weekend board
  var sortKey = "abs_gap", sortDir = -1;
  var cols = [
    { k: "coin", t: "Market", l: 1 },
    { k: "friday_px", t: "Friday price", f: function (r) { return px(r.friday_px); } },
    { k: "range_pct", t: "Range", f: function (r) { return pctu(r.range_pct); } },
    { k: "move_pct", t: "Weekend move", f: function (r) { return pct(r.move_pct); } },
    { k: "prem_max_pct", t: "Premium max", f: function (r) { return pct(r.prem_max_pct); }, tip: "mark above oracle, hourly reading" },
    { k: "prem_min_pct", t: "Premium min", f: function (r) { return pct(r.prem_min_pct); } },
    { k: "abs_gap", t: "Reopen gap", f: function (r) { return '<span class="big">' + pct(r.gap_pct) + "</span>"; } },
    { k: "oracle_jump", t: "Oracle jump", f: function (r) { return pct(num(r.oracle_gap_pct) ? r.oracle_gap_pct : r.pp_oracle_gap_pct); }, tip: "oracle at the resume against the last weekend mark" },
    { k: "oi_change_pct", t: "OI change", f: function (r) { return pct(r.oi_change_pct, 1); } },
    { k: "herd_flow_share", t: "Herd flow", f: function (r) { return num(r.herd_flow_share) ? pct(r.herd_flow_share * 100, 0) : "\u2014"; } },
    { k: "strip", t: "Strip", l: 1, nosort: 1 }
  ];
  function board() {
    var sel = $("#wk");
    var ws = D.meta.weekends.slice().reverse();
    ws.forEach(function (w) {
      var s = D.weekends.find(function (x) { return x.weekend === w; });
      if (!s) return;
      var o = document.createElement("option"); o.value = w; o.textContent = dlabel(w) + (s.holiday ? " (holiday)" : ""); sel.appendChild(o);
    });
    var first = D.weekends.slice().reverse().find(function (x) { return true; });
    sel.value = first ? first.weekend : ws[0];
    sel.onchange = drawBoard;
    var thead = $("#board thead");
    var tr = document.createElement("tr");
    cols.forEach(function (c) {
      var th = document.createElement("th"); th.textContent = c.t; if (c.l) th.className = "l";
      if (!c.nosort) { th.className += " sortable"; th.tabIndex = 0; th.onclick = th.onkeydown = function (ev) { if (ev.type === "keydown" && ev.key !== "Enter") return; if (sortKey === c.k) sortDir = -sortDir; else { sortKey = c.k; sortDir = c.k === "coin" ? 1 : -1; } drawBoard(); }; th.dataset.k = c.k; }
      tr.appendChild(th);
    });
    thead.appendChild(tr);
    drawBoard();
  }
  function stripSvg(r, scale) {
    var W = 168, H = 22, pad = 4, mid = W / 2;
    var sx = function (v) { return mid + Math.max(-scale, Math.min(scale, v)) / scale * (mid - pad); };
    var svg = el("svg", { width: W, height: H, viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "range " + r.down_pct.toFixed(1) + " to " + r.up_pct.toFixed(1) + " percent" });
    svg.appendChild(el("rect", { x: sx(r.down_pct), y: 7, width: Math.max(1, sx(r.up_pct) - sx(r.down_pct)), height: 8, fill: "currentColor", "fill-opacity": ".22" }));
    svg.appendChild(el("line", { x1: mid, x2: mid, y1: 2, y2: 20, stroke: "currentColor", "stroke-opacity": ".55", "stroke-width": 1 }));
    svg.appendChild(el("line", { x1: sx(r.move_pct), x2: sx(r.move_pct), y1: 4, y2: 18, stroke: "currentColor", "stroke-width": 2 }));
    var a = sx(r.fri_to_post_pct);
    svg.appendChild(el("path", { d: "M" + a + " 3 L" + (a + 4) + " 11 L" + a + " 19 L" + (a - 4) + " 11 Z", fill: "var(--accent)" }));
    return svg;
  }
  function drawBoard() {
    var w = $("#wk").value;
    var rows = D.rows.filter(function (r) { return r.weekend === w && r.in_universe; }).map(function (r) { r.abs_gap = Math.abs(r.gap_pct); r.oracle_jump = num(r.oracle_gap_pct) ? r.oracle_gap_pct : r.pp_oracle_gap_pct; return r; });
    rows.sort(function (a, b) {
      var x = a[sortKey], y = b[sortKey];
      if (sortKey === "coin") return sortDir * String(x).localeCompare(String(y));
      if (!num(x) && !num(y)) return 0; if (!num(x)) return 1; if (!num(y)) return -1;
      return sortDir * (x - y);
    });
    document.querySelectorAll("#board th").forEach(function (th) { th.removeAttribute("aria-sort"); if (th.dataset.k === (sortKey)) th.setAttribute("aria-sort", sortDir > 0 ? "ascending" : "descending"); });
    var scale = Math.max(3, percentile(rows.map(function (r) { return Math.max(Math.abs(r.up_pct), Math.abs(r.down_pct), Math.abs(r.fri_to_post_pct)); }), 0.95));
    var tb = $("#board tbody"); tb.innerHTML = "";
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      cols.forEach(function (c) {
        var td = document.createElement("td");
        if (c.k === "coin") { td.className = "l"; td.innerHTML = mk(r.coin); }
        else if (c.k === "strip") { td.className = "strip"; td.appendChild(stripSvg(r, scale)); }
        else td.innerHTML = c.f(r);
        if (c.k !== "coin" && c.k !== "strip" && td.textContent === "\u2014") td.className = "dim";
        tr.appendChild(td);
      });
      tb.appendChild(tr);
    });
    var s = D.weekends.find(function (x) { return x.weekend === w; }) || {};
    $("#wkinfo").textContent = rows.length + " markets" + (s.holiday ? ", next to a US market holiday (excluded from tests)" : "") + ". Strip scale \u00B1" + scale.toFixed(0) + "%.";
  }
  function percentile(a, p) { a = a.filter(num).sort(function (x, y) { return x - y; }); if (!a.length) return 0; return a[Math.min(a.length - 1, Math.floor(p * a.length))]; }

  // ---------- 2. history
  function history() {
    var ws = D.weekends;
    // chart: two bar series small multiples, drawn as one svg
    var W = Math.max(720, ws.length * 28 + 80), H = 300, L = 44, R = 12, T = 28, B = 40;
    var svg = el("svg", { width: W, height: H, viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Median absolute reopen gap and median range per weekend" });
    var maxv = Math.max.apply(null, ws.map(function (w) { return Math.max(w.median_range, w.median_abs_gap); })) * 1.1;
    var y = function (v) { return T + (H - T - B) * (1 - v / maxv); };
    var step = Math.ceil(maxv / 4);
    for (var t = 0; t <= maxv; t += step) {
      svg.appendChild(el("line", { x1: L, x2: W - R, y1: y(t), y2: y(t), class: "ax" }));
      svg.appendChild(el("text", { x: L - 6, y: y(t) + 4, "text-anchor": "end", "font-size": 11, class: "t-muted" }, t + "%"));
    }
    var bw = (W - L - R) / ws.length;
    ws.forEach(function (w, i) {
      var x0 = L + i * bw + bw * 0.12, bwi = bw * 0.38;
      svg.appendChild(el("rect", { x: x0, y: y(w.median_range), width: bwi, height: y(0) - y(w.median_range), class: "bar", "fill-opacity": ".28" }));
      svg.appendChild(el("rect", { x: x0 + bwi + 1, y: y(w.median_abs_gap), width: bwi, height: y(0) - y(w.median_abs_gap), class: w.holiday ? "bar" : "bar-a", "fill-opacity": w.holiday ? ".55" : 1 }));
      if (i % 3 === 0 || i === ws.length - 1) svg.appendChild(el("text", { x: x0 + bwi, y: H - B + 16, "text-anchor": "middle", "font-size": 10, class: "t-muted" }, dshort(w.weekend)));
    });
    svg.appendChild(el("line", { x1: L, x2: W - R, y1: y(0), y2: y(0), class: "zero" }));
    svg.appendChild(el("rect", { x: L, y: 6, width: 10, height: 10, class: "bar", "fill-opacity": ".28" }));
    svg.appendChild(el("text", { x: L + 16, y: 15, "font-size": 12, class: "t-muted" }, "weekend range"));
    svg.appendChild(el("rect", { x: L + 126, y: 6, width: 10, height: 10, class: "bar-a" }));
    svg.appendChild(el("text", { x: L + 142, y: 15, "font-size": 12, class: "t-acc", "font-weight": 600 }, "reopen gap, absolute"));
    svg.appendChild(el("text", { x: W - R, y: 15, "text-anchor": "end", "font-size": 12, class: "t-muted" }, "median across markets, % of Friday price"));
    $("#fig-gap").appendChild(svg);
    var mg = median(ws.filter(function (w) { return !w.holiday; }).map(function (w) { return w.median_abs_gap; }));
    var mr = median(ws.filter(function (w) { return !w.holiday; }).map(function (w) { return w.median_range; }));
    $("#cap-gap").textContent = "Median across weekends: reopen gap " + pctu(mg) + ", weekend range " + pctu(mr) + ". Weekend labelled by its Saturday. Dark grey bars are holiday weekends.";

    // weekend table
    var th = $("#wk-table thead"), tb = $("#wk-table tbody");
    th.innerHTML = "<tr><th class='l'>Weekend</th><th>Markets</th><th>Median |gap|</th><th>Mean |gap|</th><th>Median range</th><th class='l'>Widest range</th><th class='l'>Largest gap</th></tr>";
    ws.slice().reverse().forEach(function (w) {
      var tr = document.createElement("tr");
      tr.innerHTML = "<td class='l'>" + dlabel(w.weekend) + (w.holiday ? " <span class='dim'>holiday</span>" : "") + "</td><td>" + w.n + "</td><td class='big'>" + pctu(w.median_abs_gap) + "</td><td>" + pctu(w.mean_abs_gap) + "</td><td>" + pctu(w.median_range) + "</td><td class='l'>" + mk(w.widest_range.coin) + " " + pctu(w.widest_range.pct) + "</td><td class='l'>" + mk(w.largest_gap.coin) + " " + pct(w.largest_gap.pct) + "</td>";
      tb.appendChild(tr);
    });

    // matrix
    var coins = {}; D.rows.forEach(function (r) { if (r.in_universe) coins[r.coin] = 1; });
    var list = Object.keys(coins).sort(function (a, b) { return ((D.markets[b] || {}).oi_usd || 0) - ((D.markets[a] || {}).oi_usd || 0); });
    var byKey = {}; D.rows.forEach(function (r) { byKey[r.weekend + "|" + r.coin] = r; });
    var mh = "<tr><th class='l'>Market</th>"; ws.slice().reverse().forEach(function (w) { mh += "<th>" + dshort(w.weekend) + (w.holiday ? "*" : "") + "</th>"; }); mh += "</tr>";
    $("#matrix thead").innerHTML = mh;
    var mb = $("#matrix tbody");
    list.forEach(function (c) {
      var tr = document.createElement("tr"); var s = "<td class='l'>" + mk(c) + "</td>";
      ws.slice().reverse().forEach(function (w) { var r = byKey[w.weekend + "|" + c]; if (!r) s += "<td class='dim'>\u00B7</td>"; else { var big = Math.abs(r.gap_pct) >= 5; s += "<td" + (big ? " class='big'" : "") + ">" + (r.gap_pct > 0 ? "+" : "") + r.gap_pct.toFixed(1) + "</td>"; } });
      tr.innerHTML = s; mb.appendChild(tr);
    });
    $("#matrix").style.minWidth = (140 + ws.length * 52) + "px";
  }

  // ---------- 3. tests
  function ci(a, d, u) { if (!a) return "\u2014"; d = d === undefined ? 2 : d; return (u === "pp" ? pp(a[0], d) : a[0].toFixed(d)) + " [" + a[1].toFixed(d) + ", " + a[2].toFixed(d) + "]"; }
  function crosses(a) { return a && a[1] <= 0 && a[2] >= 0; }
  function tests() {
    var A = D.analysis, body = $("#tests-body"); body.innerHTML = "";
    var sd = A.signed_drift, sp = A.signed_premium, sz = A.size_range;
    body.appendChild(h("h3", "A. Does the weekend drift predict the signed gap?"));
    body.appendChild(h("p", "Forecast: the gap equals a line in the weekend move, fitted on earlier weekends. Baselines: a gap of zero (the weekend price was right) and the average past gap. Scored on " + sd.n_rows + " market-weekends over " + sd.n_weekends + " weekends, " + dshort(sd.first_weekend) + " to " + dshort(sd.last_weekend) + "."));
    body.appendChild(table(["Measure", "Value, with 95% interval"], [
      ["Mean absolute error, line in the weekend move", pctu(sd.mae_model)],
      ["Mean absolute error, baseline gap = 0", pctu(sd.mae_zero)],
      ["Mean absolute error, baseline = past average gap", pctu(sd.mae_mean)],
      ["Error cut versus zero baseline (percentage points)", ci(sd.gain_vs_zero, 3, "pp")],
      ["Error cut versus past-average baseline", ci(sd.gain_vs_mean, 3, "pp")],
      ["Share of weekends-markets where the drift had the sign of the gap", ci(sd.hit_rate.map(function (v) { return v * 100; }), 1) + "%"],
      ["Spearman rank correlation, drift against gap", ci(sd.spearman, 3)]
    ]));
    body.appendChild(verdict(sd.gain_vs_zero, "The weekend move",
      "cut the forecast error against a gap of zero",
      "Mean slope of the fitted line was " + sd.mean_slope.toFixed(3) + ": " + (sd.mean_slope < 0 ? "a negative slope means a weekend rise tended to be followed by a fall at the reopen." : "a positive slope means a weekend rise tended to be followed by a further rise at the reopen.")));
    body.appendChild(h("p", "Same test with the premium (how far the mark sat above the oracle, last hourly reading before the stock price returned) as the predictor: error cut versus zero " + ci(sp.gain_vs_zero, 3, "pp") + " points over " + sp.n_rows + " market-weekends; rank correlation " + ci(sp.spearman, 3) + "."));
    body.appendChild(verdict(sp.gain_vs_zero, "The premium", "cut the forecast error against a gap of zero", ""));
    body.appendChild(h("h3", "B. Does a wide weekend range predict a large gap?"));
    body.appendChild(h("p", "Forecast the size of the gap (absolute value) from the weekend range, against two baselines: the pooled average past size, and the market's own average past size. " + sz.n_rows + " market-weekends over " + sz.n_weekends + " weekends."));
    body.appendChild(table(["Measure", "Value, with 95% interval"], [
      ["Mean absolute error, line in the range", pctu(sz.mae_model)],
      ["Mean absolute error, pooled average", pctu(sz.mae_pooled)],
      ["Mean absolute error, market's own average", pctu(sz.mae_own)],
      ["Error cut versus pooled average (percentage points)", ci(sz.gain_vs_pooled, 3, "pp")],
      ["Error cut versus own average", ci(sz.gain_vs_own, 3, "pp")],
      ["Spearman rank correlation, range against size of gap", ci(sz.spearman, 3)]
    ]));
    body.appendChild(verdict(sz.gain_vs_pooled, "The weekend range", "cut the forecast error of the gap's size against the pooled average", crosses(sz.gain_vs_own) || sz.gain_vs_own[0] <= 0 ? "Against each market's own past average size, though, the range gives no improvement (" + pp(sz.gain_vs_own[0], 3) + ", interval " + pp(sz.gain_vs_own[1], 3) + " to " + pp(sz.gain_vs_own[2], 3) + "): much of the pooled gain is simply that some markets are always wilder than others." : ""));
    drawForest(); drawScatter();
  }
  function table(head, rows) {
    var w = document.createElement("div"); w.className = "tablewrap";
    var t = document.createElement("table"); t.style.minWidth = "0";
    t.innerHTML = "<thead><tr><th class='l'>" + head[0] + "</th><th>" + head[1] + "</th></tr></thead><tbody>" + rows.map(function (r) { return "<tr><td class='l' style='white-space:normal'>" + r[0] + "</td><td>" + r[1] + "</td></tr>"; }).join("") + "</tbody>";
    w.appendChild(t); return w;
  }
  function verdict(g, subject, did, extra) {
    var d = document.createElement("p"); d.className = "verdict";
    if (!g) { d.textContent = "Not enough data yet."; return d; }
    if (crosses(g)) d.innerHTML = "<b>No improvement shown.</b> " + subject + " did not " + did + ": the change is " + pp(g[0], 3) + " percentage points and its 95% interval (" + pp(g[1], 3) + " to " + pp(g[2], 3) + ") includes zero. " + extra;
    else if (g[1] > 0) d.innerHTML = "<b>An improvement, in this sample.</b> " + subject + " " + did + " by " + pp(g[0], 3) + " percentage points (95% interval " + pp(g[1], 3) + " to " + pp(g[2], 3) + "). This is a statement about the past weekends tested, not a trading rule. " + extra;
    else d.innerHTML = "<b>Worse than the baseline.</b> " + subject + " raised the error by " + (-g[0]).toFixed(3) + " percentage points (95% interval " + pp(g[1], 3) + " to " + pp(g[2], 3) + "). " + extra;
    return d;
  }
  function drawForest() {
    var A = D.analysis;
    var items = [
      ["Weekend move \u2192 gap, vs zero", A.signed_drift.gain_vs_zero],
      ["Weekend move \u2192 gap, vs past mean", A.signed_drift.gain_vs_mean],
      ["Premium \u2192 gap, vs zero", A.signed_premium.gain_vs_zero],
      ["Range \u2192 size of gap, vs pooled", A.size_range.gain_vs_pooled],
      ["Range \u2192 size of gap, vs own history", A.size_range.gain_vs_own],
      ["Herd flow added to drift", A.herd.gain_herd_over_base]
    ].filter(function (i) { return i[1]; });
    var W = 720, rowH = 36, T = 28, B = 36, L = 250, R = 24, H = T + B + rowH * items.length;
    var lo = Math.min.apply(null, items.map(function (i) { return i[1][1]; }).concat([-0.05])), hi = Math.max.apply(null, items.map(function (i) { return i[1][2]; }).concat([0.05]));
    var m = (hi - lo) * 0.08; lo -= m; hi += m;
    var x = function (v) { return L + (v - lo) / (hi - lo) * (W - L - R); };
    var svg = el("svg", { width: W, height: H, viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Out-of-sample error cut with 95 percent intervals" });
    var step = niceStep((hi - lo) / 5);
    for (var t = Math.ceil(lo / step) * step; t <= hi; t += step) {
      svg.appendChild(el("line", { x1: x(t), x2: x(t), y1: T, y2: H - B, class: "ax" }));
      svg.appendChild(el("text", { x: x(t), y: H - B + 16, "text-anchor": "middle", "font-size": 11, class: "t-muted" }, (Math.abs(t) < 1e-9 ? "0" : t.toFixed(step < 0.1 ? 2 : 1))));
    }
    svg.appendChild(el("line", { x1: x(0), x2: x(0), y1: T - 6, y2: H - B, class: "zero" }));
    items.forEach(function (it, i) {
      var yy = T + rowH * i + rowH / 2, g = it[1], good = g[1] > 0;
      svg.appendChild(el("text", { x: L - 12, y: yy + 4, "text-anchor": "end", "font-size": 13 }, it[0]));
      svg.appendChild(el("line", { x1: x(g[1]), x2: x(g[2]), y1: yy, y2: yy, class: good ? "whisk-a" : "whisk" }));
      svg.appendChild(el("line", { x1: x(g[1]), x2: x(g[1]), y1: yy - 5, y2: yy + 5, class: good ? "whisk-a" : "whisk" }));
      svg.appendChild(el("line", { x1: x(g[2]), x2: x(g[2]), y1: yy - 5, y2: yy + 5, class: good ? "whisk-a" : "whisk" }));
      svg.appendChild(el("rect", { x: x(g[0]) - 4, y: yy - 4, width: 8, height: 8, class: good ? "bar-a" : "bar" }));
    });
    svg.appendChild(el("text", { x: x(0) + 6, y: 16, "font-size": 12, class: "t-muted" }, "better than baseline \u2192"));
    svg.appendChild(el("text", { x: x(0) - 6, y: 16, "text-anchor": "end", "font-size": 12, class: "t-muted" }, "\u2190 worse"));
    $("#fig-forest").appendChild(svg);
  }
  function niceStep(s) { var p = Math.pow(10, Math.floor(Math.log10(s))); var f = s / p; return (f < 1.5 ? 1 : f < 3.5 ? 2 : f < 7.5 ? 5 : 10) * p; }
  function drawScatter() {
    var data = D.rows.filter(function (r) { return r.in_universe && !r.holiday && num(r.move_pct) && num(r.gap_pct); });
    var lim = 12, W = 720, H = 420, L = 52, R = 16, T = 30, B = 44;
    var sx = function (v) { return L + (Math.max(-lim, Math.min(lim, v)) + lim) / (2 * lim) * (W - L - R); };
    var sy = function (v) { return T + (1 - (Math.max(-lim, Math.min(lim, v)) + lim) / (2 * lim)) * (H - T - B); };
    var svg = el("svg", { width: W, height: H, viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Weekend move against reopen gap, one dot per market-weekend" });
    for (var t = -lim; t <= lim; t += 4) {
      svg.appendChild(el("line", { x1: sx(t), x2: sx(t), y1: T, y2: H - B, class: "ax" }));
      svg.appendChild(el("line", { x1: L, x2: W - R, y1: sy(t), y2: sy(t), class: "ax" }));
      svg.appendChild(el("text", { x: sx(t), y: H - B + 16, "text-anchor": "middle", "font-size": 11, class: "t-muted" }, t + "%"));
      svg.appendChild(el("text", { x: L - 6, y: sy(t) + 4, "text-anchor": "end", "font-size": 11, class: "t-muted" }, t + "%"));
    }
    svg.appendChild(el("line", { x1: sx(0), x2: sx(0), y1: T, y2: H - B, class: "zero" }));
    svg.appendChild(el("line", { x1: L, x2: W - R, y1: sy(0), y2: sy(0), class: "zero" }));
    var out = 0;
    data.forEach(function (r) { if (Math.abs(r.move_pct) > lim || Math.abs(r.gap_pct) > lim) out++; svg.appendChild(el("circle", { cx: sx(r.move_pct), cy: sy(r.gap_pct), r: 2.6, class: "dot" })); });
    // descriptive fit on all rows, clipped data
    var xs = data.map(function (r) { return Math.max(-lim, Math.min(lim, r.move_pct)); }), ys = data.map(function (r) { return Math.max(-lim, Math.min(lim, r.gap_pct)); });
    var n = xs.length, mx = xs.reduce(function (a, b) { return a + b; }, 0) / n, my = ys.reduce(function (a, b) { return a + b; }, 0) / n;
    var sxy = 0, sxx = 0, syy = 0; for (var i = 0; i < n; i++) { sxy += (xs[i] - mx) * (ys[i] - my); sxx += (xs[i] - mx) * (xs[i] - mx); syy += (ys[i] - my) * (ys[i] - my); }
    var b = sxy / sxx, a0 = my - b * mx, r = sxy / Math.sqrt(sxx * syy);
    svg.appendChild(el("line", { x1: sx(-lim), x2: sx(lim), y1: sy(a0 - b * lim), y2: sy(a0 + b * lim), class: "ln-a" }));
    svg.appendChild(el("text", { x: W - R - 4, y: T - 8, "text-anchor": "end", "font-size": 12, class: "t-acc", "font-weight": 600 }, "line through all dots: slope " + b.toFixed(2) + ", r = " + r.toFixed(2)));
    svg.appendChild(el("text", { x: (L + W - R) / 2, y: H - 6, "text-anchor": "middle", "font-size": 12, class: "t-muted" }, "Weekend move, % of Friday price"));
    svg.appendChild(el("text", { x: L, y: Math.max(12, T - 8), "font-size": 12, class: "t-muted" }, "Reopen gap, % of Friday price"));
    $("#fig-scatter").appendChild(svg);
    $("#cap-scatter").textContent = "One dot per market-weekend (" + n + " dots; " + out + " beyond \u00B1" + lim + "% are pinned to the edge). The line is a description of all the dots together, fitted after the fact; it is not the out-of-sample forecast scored above.";
  }

  // ---------- 4. herd
  function herd() {
    var ws = D.meta.weekends.slice().reverse();
    var withHerd = ws.find(function (w) { return D.rows.some(function (r) { return r.weekend === w && r.in_universe && num(r.herd_flow_share); }); });
    var th = $("#herd-table thead"), tb = $("#herd-table tbody");
    th.innerHTML = "<tr><th class='l'>Market</th><th>Wallets</th><th>Flow</th><th>Flow share</th><th>Long share, start</th><th>Long share, end</th><th>Weekend move</th><th>Reopen gap</th></tr>";
    if (!withHerd) { $("#herdinfo").textContent = "No herd readings yet."; }
    else {
      $("#herdinfo").textContent = "Most recent weekend with herd readings: " + dlabel(withHerd) + ".";
      D.rows.filter(function (r) { return r.weekend === withHerd && r.in_universe && num(r.herd_flow_share); })
        .sort(function (a, b) { return Math.abs(b.herd_flow_usd) - Math.abs(a.herd_flow_usd); }).slice(0, 25).forEach(function (r) {
          var tr = document.createElement("tr");
          tr.innerHTML = "<td class='l'>" + mk(r.coin) + "</td><td>" + r.herd_n + "</td><td>" + usd(r.herd_flow_usd) + "</td><td class='big'>" + pct(r.herd_flow_share * 100, 0) + "</td><td>" + (num(r.herd_long_share_stop) ? pctu(r.herd_long_share_stop * 100, 0) : "\u2014") + "</td><td>" + (num(r.herd_long_share_end) ? pctu(r.herd_long_share_end * 100, 0) : "\u2014") + "</td><td>" + pct(r.move_pct) + "</td><td>" + pct(r.gap_pct) + "</td>";
          tb.appendChild(tr);
        });
    }
    var H = D.analysis.herd, HA = D.analysis.herd_alone, body = $("#herd-body"); body.innerHTML = "";
    if (!H || !H.n_rows) { body.appendChild(h("p", "Not enough weekends with herd readings to score yet.")); return; }
    body.appendChild(h("h3", "Does the herd add anything to the weekend move?"));
    body.appendChild(h("p", "Same out-of-sample method as test A, on the " + H.n_rows + " market-weekends over " + H.n_weekends + " weekends where at least three cohort wallets were visible (" + H.n_all + " readings in all; the first weekends are used only to fit). The forecast adds the herd's flow share to the weekend-move line."));
    body.appendChild(table(["Measure", "Value, with 95% interval"], [
      ["Error cut by adding the herd to the drift line (percentage points)", ci(H.gain_herd_over_base, 3, "pp")],
      ["Error cut of drift + herd versus gap = 0", ci(H.gain_herd_over_zero, 3, "pp")],
      ["Share of readings where the herd's flow had the sign of the gap", ci(H.herd_hit_rate.map(function (v) { return v * 100; }), 1) + "%"],
      ["Spearman rank correlation, herd flow against gap", ci(H.herd_spearman, 3)],
      ["Spearman rank correlation, weekend move against gap, same rows", ci(H.drift_spearman, 3)]
    ]));
    body.appendChild(verdict(H.gain_herd_over_base, "Adding the herd's flow", "cut the error beyond the weekend move alone", "The herd's own wallets are chosen by their recent profit, so even a positive result would be flattered by hindsight (see METHOD.md)."));
  }

  // ---------- 5. verification
  function verify() {
    var V = D.verify, th = $("#verify thead"), tb = $("#verify tbody");
    th.innerHTML = "<tr><th class='l'>Claim</th><th>Reported</th><th>Recomputed from Perpys CSV</th><th>From Hyperliquid candles</th></tr>";
    var P = V.perpys_csv_recomputed || {}, C = V.candles_same_markets || {}, M = V.mstr || {};
    var rows = [
      ["Median reopen gap, 5\u20136 Dec, the 24 markets their page shows (oracle after the resume against the last weekend mark)", "2.04%", pctu(P.median_abs_oracle_gap_shown_pct) + " (" + P.markets_shown + " markets)", "not measurable: the API has no oracle history"],
      ["Same median over every market in their CSV", "\u2014", pctu(P.median_abs_oracle_gap_all_pct) + " (" + P.markets_all + " markets)", "\u2014"],
      ["Same median, trade.xyz markets only", "\u2014", pctu(P.median_abs_oracle_gap_xyz_only_pct) + " (" + P.xyz_markets + " markets)", "\u2014"],
      ["This page's reopen gap (to Monday 10:00 New York), same markets that are in both", "\u2014", pctu(C.perpys_median_abs_oracle_gap_pct) + " (their gap, " + C.markets + " markets)", pctu(C.median_abs_gap_to_monday_open_pct) + " (this page's gap)"],
      ["xyz:MSTR weekend range, 5\u20136 Dec", "13.51%", pctu(P.widest_range && P.widest_range.pct) + " (widest in CSV: " + (P.widest_range ? P.widest_range.coin : "?") + ")", pctu(M.candle_range_pct) + " (candle highs and lows)"],
      ["Median weekend range, same markets", "\u2014", pctu(C.perpys_median_range_pct), pctu(C.median_range_pct)]
    ];
    rows.forEach(function (r) { var tr = document.createElement("tr"); tr.innerHTML = "<td class='l' style='white-space:normal;min-width:280px'>" + r[0] + "</td><td>" + r[1] + "</td><td>" + r[2] + "</td><td>" + r[3] + "</td>"; tb.appendChild(tr); });
    var b = $("#verify-body"), O = V.overlap;
    var s = "<p class='cap'>";
    if (O) s += "Across the " + O.market_weekends + " market-weekends both sources cover: range correlation " + O.range_corr.toFixed(2) + " (candle range is " + O.range_ratio_median.toFixed(2) + " times theirs at the median, because candles catch moves between hourly readings); weekend-move correlation " + O.move_corr.toFixed(2) + "; correlation between their oracle resume gap and this page's Monday gap " + O.gap_corr_monday_vs_oracle_resume.toFixed(2) + ". ";
    s += "Result: the 2.04% reproduces exactly from their CSV, but only for the 24 markets their page shows; across all " + (P.markets_all || "?") + " markets in the CSV it is " + pctu(P.median_abs_oracle_gap_all_pct) + ". It measures a different gap from this page's (a jump at the resume, not the move to Monday 10:00), so the two figures should not be set side by side.</p>";
    b.innerHTML = s;
  }

  // ---------- limits
  function limits() {
    var L = [
      ["Price history", "The API keeps only the latest 5000 hourly candles per market (about 208 days). Older weekends exist here only if an earlier run archived them. Readings are hourly, so moves inside an hour show up only as candle highs and lows."],
      ["Oracle and open interest", "The API has no history of the oracle or of open interest. OI change and the oracle's jump at the resume come from the Perpys archive for the weekends it covers, and from this project's own hourly snapshots from 8 December 2026 onward. Elsewhere they are blank, not zero."],
      ["Which markets", "US-listed stock perpetuals with at least " + usd(D.meta.oi_floor_usd) + " of open interest today. A market that has since shrunk or been delisted is missing, which can understate large gaps."],
      ["Weekends", "Weekends next to a US market holiday are shown but kept out of the tests. Windows: " + Object.keys(D.meta.windows).map(function (k) { return D.meta.windows[k]; }).join("; ") + "."],
      ["The herd", "The cohort is today's top traders by recent profit, applied to past weekends, so it is flattered by hindsight. Fills older than a wallet's latest 10,000 are not available, so busy wallets drop out of earlier weekends."],
      ["Sample size", "Weekends are few and markets within a weekend move together, so the intervals are wide. A null result here means the test could not tell, not that the effect is zero."]
    ];
    var dl = $("#limits");
    L.forEach(function (x) { dl.appendChild(h("dt", x[0])); dl.appendChild(h("dd", x[1])); });
  }
})();
