/* Healthcare Reporting Warehouse site. Plain JS, no build step, data from data/site_data.js. */
(function () {
  "use strict";
  var D = window.HRW;
  var PALETTE = ["#2563eb", "#ea580c", "#16a34a", "#db2777", "#7c3aed", "#0891b2", "#ca8a04", "#64748b"];
  var $ = function (sel) { return document.querySelector(sel); };

  function esc(v) {
    return String(v === null || v === undefined ? "" : v)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function fmt(v, unit) {
    if (v === null || v === undefined || v === "") return "";
    if (typeof v !== "number") return esc(v);
    var s = Math.abs(v) >= 1000 ? Math.round(v).toLocaleString("en-US") : (Math.round(v * 100) / 100).toLocaleString("en-US");
    return unit === "$" ? "$" + s : s;
  }
  function pretty(col) { return col.replace(/_/g, " ").replace(/\bpct\b/, "%"); }
  function rowsAsObjects(r) {
    return r.rows.map(function (row) { var o = {}; r.columns.forEach(function (c, i) { o[c] = row[i]; }); return o; });
  }

  /* ---------- charts (inline SVG) ---------- */
  function chartData(spec, objs) {
    if (spec.filter) objs = objs.filter(function (o) { return Object.keys(spec.filter).every(function (k) { return o[k] === spec.filter[k]; }); });
    var xs = [], seen = {};
    objs.forEach(function (o) { if (!seen[o[spec.x]]) { seen[o[spec.x]] = 1; xs.push(o[spec.x]); } });
    if (spec.limit) xs = xs.slice(0, spec.limit);
    var series = [], values = {};
    if (spec.series) {
      var ss = {};
      objs.forEach(function (o) {
        if (!ss[o[spec.series]]) { ss[o[spec.series]] = 1; series.push(o[spec.series]); }
        values[o[spec.x] + "\u0000" + o[spec.series]] = o[spec.y];
      });
    } else {
      series = Array.isArray(spec.y) ? spec.y : [spec.y];
      objs.forEach(function (o) { series.forEach(function (s) { values[o[spec.x] + "\u0000" + s] = o[s]; }); });
    }
    return { xs: xs, series: series, get: function (x, s) { var v = values[x + "\u0000" + s]; return typeof v === "number" ? v : null; } };
  }

  function niceMax(v) {
    if (v <= 0) return 1;
    var p = Math.pow(10, Math.floor(Math.log10(v))), n = v / p;
    return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * p;
  }

  function renderChart(spec, objs) {
    var d = chartData(spec, objs), W = 720, H = 300, L = 56, R = 12, T = 14, B = 86;
    var pw = W - L - R, ph = H - T - B, stacked = !!spec.stacked;
    var max = 0;
    d.xs.forEach(function (x) {
      var tot = 0;
      d.series.forEach(function (s) { var v = d.get(x, s) || 0; tot += v; if (!stacked) max = Math.max(max, v); });
      if (stacked) max = Math.max(max, tot);
    });
    max = niceMax(max * 1.05);
    var y = function (v) { return T + ph - (v / max) * ph; };
    var out = ['<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Chart">'];
    for (var g = 0; g <= 4; g++) {
      var gv = max * g / 4, gy = y(gv);
      out.push('<line x1="' + L + '" x2="' + (W - R) + '" y1="' + gy + '" y2="' + gy + '" stroke="#e2e8f0"/>');
      out.push('<text x="' + (L - 6) + '" y="' + (gy + 4) + '" text-anchor="end" font-size="11" fill="#64748b">' + fmt(gv, spec.unit) + "</text>");
    }
    var step = pw / Math.max(d.xs.length, 1);
    var labelEvery = Math.ceil(d.xs.length / 16);
    d.xs.forEach(function (x, i) {
      if (i % labelEvery) return;
      var cx = L + step * i + step / 2, label = String(x).length > 22 ? String(x).slice(0, 21) + "…" : x;
      out.push('<text transform="translate(' + cx + "," + (T + ph + 12) + ') rotate(-35)" text-anchor="end" font-size="11" fill="#334155">' + esc(label) + "</text>");
    });
    if (spec.type === "line") {
      d.series.forEach(function (s, si) {
        var pts = [], color = PALETTE[si % PALETTE.length];
        d.xs.forEach(function (x, i) { var v = d.get(x, s); if (v !== null) pts.push([L + step * i + step / 2, y(v), x, v]); });
        out.push('<polyline fill="none" stroke="' + color + '" stroke-width="2.2" points="' + pts.map(function (p) { return p[0] + "," + p[1]; }).join(" ") + '"/>');
        pts.forEach(function (p) {
          out.push('<circle cx="' + p[0] + '" cy="' + p[1] + '" r="3" fill="' + color + '"><title>' + esc(s) + " · " + esc(p[2]) + ": " + fmt(p[3], spec.unit) + "</title></circle>");
        });
      });
    } else {
      var n = d.series.length, bw = stacked ? step * 0.7 : (step * 0.8) / n;
      d.xs.forEach(function (x, i) {
        var base = 0;
        d.series.forEach(function (s, si) {
          var v = d.get(x, s); if (v === null) return;
          var color = PALETTE[si % PALETTE.length], bx, by, bh;
          if (stacked) { bx = L + step * i + step * 0.15; by = y(base + v); bh = y(base) - y(base + v); base += v; }
          else { bx = L + step * i + step * 0.1 + bw * si; by = y(v); bh = T + ph - y(v); }
          out.push('<rect x="' + bx.toFixed(1) + '" y="' + by.toFixed(1) + '" width="' + Math.max(bw - 1, 1).toFixed(1) + '" height="' + Math.max(bh, 0).toFixed(1) + '" fill="' + color + '" rx="1.5"><title>' + esc(x) + " · " + esc(pretty(String(s))) + ": " + fmt(v, spec.unit) + "</title></rect>");
        });
      });
    }
    out.push('<line x1="' + L + '" x2="' + (W - R) + '" y1="' + (T + ph) + '" y2="' + (T + ph) + '" stroke="#94a3b8"/></svg>');
    var legend = d.series.length > 1 ? '<div class="legend">' + d.series.map(function (s, si) {
      return '<span><i style="background:' + PALETTE[si % PALETTE.length] + '"></i>' + esc(pretty(String(s))) + "</span>";
    }).join("") + "</div>" : "";
    var note = spec.filter ? '<div class="legend">Chart shows ' + Object.keys(spec.filter).map(function (k) { return esc(pretty(k)) + " = " + esc(spec.filter[k]); }).join(", ") + "; the table has every period.</div>" : "";
    return '<div class="chart">' + out.join("") + "</div>" + legend + note;
  }

  /* ---------- tables + SQL ---------- */
  function table(columns, rows, limit) {
    var h = '<div class="table-wrap"><table><thead><tr>' + columns.map(function (c) { return "<th>" + esc(pretty(c)) + "</th>"; }).join("") + "</tr></thead><tbody>";
    rows.forEach(function (r, i) {
      h += "<tr" + (limit && i >= limit ? ' class="extra" hidden' : "") + ">" + r.map(function (v) {
        return typeof v === "number" ? '<td class="num">' + fmt(v) + "</td>" : "<td>" + esc(v) + "</td>";
      }).join("") + "</tr>";
    });
    return h + "</tbody></table></div>";
  }

  var KW = /\b(SELECT|FROM|WHERE|JOIN|LEFT|INNER|CROSS|ON|AND|OR|NOT|IN|AS|WITH|GROUP BY|ORDER BY|HAVING|CASE|WHEN|THEN|ELSE|END|OVER|PARTITION BY|ROW_NUMBER|COUNT|SUM|AVG|MIN|MAX|ROUND|DISTINCT|LIMIT|UNION ALL|EXISTS|BETWEEN|IS|NULL|COALESCE|NULLIF|CAST|INTEGER|DESC|ASC)\b/g;
  function highlightSql(sql) {
    return sql.split("\n").map(function (line) {
      var i = line.indexOf("--"), code = i >= 0 ? line.slice(0, i) : line, comment = i >= 0 ? line.slice(i) : "";
      var parts = esc(code).split(/('(?:[^']|'')*')/);
      code = parts.map(function (p, j) { return j % 2 ? '<span class="s">' + p + "</span>" : p.replace(KW, '<span class="k">$1</span>'); }).join("");
      return code + (comment ? '<span class="c">' + esc(comment) + "</span>" : "");
    }).join("\n");
  }

  /* ---------- overview ---------- */
  function renderOverview() {
    var w = D.summary.warehouse, k = D.summary.reports;
    var worstPayer = Object.keys(k.denial_rate_by_payer_pct)[0];
    var tiles = [
      [w.patients.toLocaleString("en-US"), "synthetic patients, " + w.patients_with_history + " with SCD2 history"],
      [w.encounters.toLocaleString("en-US"), "encounters loaded (inpatient, ED, office, virtual)"],
      [k.readmit_rate_pct + "%", "30-day readmissions; heart failure " + k.readmit_hf_pct + "%"],
      [w.no_show_in_person_pct + "% vs " + w.no_show_virtual_pct + "%", "no-show rate, in person vs virtual"],
      [w.ed_median_admitted_h + " h", "median ED stay for admitted patients (" + w.ed_median_discharged_h + " h if discharged)"],
      [k.denial_rate_by_payer_pct[worstPayer] + "%", "initial denial rate at " + worstPayer],
      [k.ar_over_120_pct + "%", "of open A/R is older than 120 days"],
      [D.summary.validations.filter(function (c) { return c.passed; }).length + " / " + D.summary.validations.length, "validation checks passing"]
    ];
    $("#kpis").innerHTML = tiles.map(function (t) { return '<div class="kpi"><b>' + esc(t[0]) + "</b><span>" + esc(t[1]) + "</span></div>"; }).join("");
    $("#report-index").innerHTML = D.reports.map(function (r, i) {
      return '<a href="#reports/' + r.id + '"><b>' + (i + 1) + ". " + esc(r.title) + "</b><small>" + esc(r.question) + "</small></a>";
    }).join("");
  }

  /* ---------- reports ---------- */
  function renderReports() {
    $("#report-chips").innerHTML = D.reports.map(function (r, i) {
      return '<a class="chip" href="#reports/' + r.id + '">' + (i + 1) + ". " + esc(r.title.split(" (")[0]) + "</a>";
    }).join("");
    $("#report-cards").innerHTML = D.reports.map(function (r, i) {
      var objs = rowsAsObjects(r), limit = 12, more = r.rows.length > limit;
      return '<article class="card report" id="' + r.id + '">' +
        "<h3>" + (i + 1) + ". " + esc(r.title) + "</h3>" +
        '<p class="q"><strong>Business question:</strong> ' + esc(r.question) + "</p>" +
        '<p class="meta"><strong>Grain:</strong> ' + esc(r.grain) + " · " + r.rows.length + " rows</p>" +
        (r.chart ? renderChart(r.chart, objs) : "") +
        table(r.columns, r.rows, more ? limit : 0) +
        '<div class="card-actions">' + (more ? '<button class="btn" data-toggle="' + r.id + '">Show all ' + r.rows.length + " rows</button>" : "") +
        '<a href="data/reports/' + r.id + '.csv" download>Download CSV</a><span>Source: <code>' + esc(r.file) + "</code></span></div>" +
        "<details><summary>Definitions</summary><ul class=\"defs\">" + r.definitions.map(function (d) { return "<li>" + esc(d) + "</li>"; }).join("") + "</ul></details>" +
        '<details><summary>SQL</summary><pre class="sql"><code>' + highlightSql(r.sql) + "</code></pre></details>" +
        "</article>";
    }).join("");
    document.querySelectorAll("[data-toggle]").forEach(function (b) {
      b.addEventListener("click", function () {
        var card = document.getElementById(b.getAttribute("data-toggle")), extra = card.querySelectorAll("tr.extra");
        var show = extra.length && extra[0].hidden;
        extra.forEach(function (tr) { tr.hidden = !show; });
        b.textContent = show ? "Show fewer rows" : "Show all " + (extra.length + 12) + " rows";
      });
    });
  }

  /* ---------- dictionary search ---------- */
  var layerFilter = "all";
  function hl(text, q) {
    var s = esc(text);
    if (!q) return s;
    var re = new RegExp("(" + q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig");
    return s.replace(re, "<mark>$1</mark>");
  }
  function renderDictionary() {
    var q = ($("#dict-search").value || "").trim().toLowerCase();
    var nTables = 0, nCols = 0, html = "";
    D.dictionary.tables.forEach(function (t) {
      if (layerFilter !== "all" && t.layer !== layerFilter) return;
      var tableHit = !q || (t.name + " " + t.description + " " + t.grain + " " + (t.lineage || "")).toLowerCase().indexOf(q) >= 0;
      var cols = t.columns.filter(function (c) { return !q || tableHit || (c.name + " " + c.description + " " + c.role + " " + c.references).toLowerCase().indexOf(q) >= 0; });
      if (!cols.length) return;
      nTables++; nCols += cols.length;
      html += '<article class="card dict-table" data-table="' + t.name + '"><h3><code>' + hl(t.name, q) + '</code><span class="layer ' + t.layer + '">' + t.layer + "</span></h3>" +
        "<p>" + hl(t.description, q) + "</p>" +
        '<p class="meta"><strong>Grain:</strong> ' + hl(t.grain, q) + (t.scd ? " · <strong>History:</strong> " + esc(t.scd) : "") +
        (t.lineage ? " · <strong>Lineage:</strong> " + hl(t.lineage, q) : "") + (t.row_count !== null ? " · " + t.row_count.toLocaleString("en-US") + " rows" : "") + "</p>" +
        '<div class="table-wrap"><table><thead><tr><th>Column</th><th>Type</th><th>Role</th><th>Description</th></tr></thead><tbody>' +
        cols.map(function (c) {
          return "<tr><td><code>" + hl(c.name, q) + "</code></td><td>" + esc(c.type) + "</td><td>" + esc(c.role) + (c.references ? " → <code>" + hl(c.references, q) + "</code>" : "") +
            '</td><td class="desc">' + hl(c.description, q) + "</td></tr>";
        }).join("") + "</tbody></table></div></article>";
    });
    $("#dict-results").innerHTML = html || '<p class="hint">No tables or columns match “' + esc(q) + "”.</p>";
    $("#dict-count").textContent = q || layerFilter !== "all"
      ? nCols + " columns in " + nTables + " tables match"
      : D.dictionary.tables.length + " tables, " + nCols + " columns";
  }
  function setupDictionary() {
    var layers = [["all", "All"], ["fact", "Facts"], ["dimension", "Dimensions"], ["source", "Source"], ["control", "ETL control"]];
    $("#layer-chips").innerHTML = layers.map(function (l) { return '<button class="chip" data-layer="' + l[0] + '" aria-pressed="' + (l[0] === "all") + '">' + l[1] + "</button>"; }).join("");
    document.querySelectorAll("[data-layer]").forEach(function (b) {
      b.addEventListener("click", function () {
        layerFilter = b.getAttribute("data-layer");
        document.querySelectorAll("[data-layer]").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
        renderDictionary();
      });
    });
    $("#dict-search").addEventListener("input", function () {
      renderDictionary();
      var q = $("#dict-search").value.trim();
      history.replaceState(null, "", "#dictionary" + (q ? "?q=" + encodeURIComponent(q) : ""));
    });
  }

  /* ---------- quality ---------- */
  function renderQuality() {
    $("#checks").innerHTML = D.summary.validations.map(function (c) {
      return '<div class="check"><span class="badge' + (c.passed ? "" : " fail") + '">' + (c.passed ? "PASS" : "FAIL") + "</span><div><b>" + esc(c.check) + "</b><br><small><code>sql/validation/" + esc(c.file) + "</code> · " + c.failures + " failing rows</small></div></div>";
    }).join("");
    var a = D.summary.load_audit.slice(1);
    $("#audit").innerHTML = table(["step", "target", "source", "source rows", "loaded", "rejected", "status"],
      a.map(function (r) { return [r.step_name, r.target_table, r.source_table, r.source_rows, r.rows_loaded, r.rows_rejected, r.status]; })).replace(/^<div class="table-wrap">|<\/div>$/g, "");
    $("#dq").innerHTML = table(["source table", "rule", "action", "rows"],
      D.summary.warehouse.dq_exceptions.map(function (r) { return [r.source_table, r.rule_name, r.action_taken, r.rows]; })).replace(/^<div class="table-wrap">|<\/div>$/g, "");
  }

  /* ---------- routing ---------- */
  function route() {
    var hash = location.hash.replace(/^#/, ""), parts = hash.split("?"), path = parts[0].split("/");
    var tab = ["overview", "reports", "dictionary", "erd", "quality"].indexOf(path[0]) >= 0 ? path[0] : "overview";
    document.querySelectorAll(".tab").forEach(function (s) { s.hidden = s.id !== "tab-" + tab; });
    document.querySelectorAll("[data-tab]").forEach(function (a) {
      if (a.getAttribute("data-tab") === tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    if (tab === "dictionary" && parts[1]) {
      var m = /(?:^|&)q=([^&]*)/.exec(parts[1]);
      if (m && $("#dict-search").value !== decodeURIComponent(m[1])) { $("#dict-search").value = decodeURIComponent(m[1]); renderDictionary(); }
    }
    if (tab === "reports" && path[1]) {
      var el = document.getElementById(path[1]);
      if (el) setTimeout(function () { el.scrollIntoView({ block: "start" }); }, 0);
    } else {
      window.scrollTo(0, 0);
    }
  }

  renderOverview();
  renderReports();
  setupDictionary();
  renderDictionary();
  renderQuality();
  window.addEventListener("hashchange", route);
  route();
  document.body.setAttribute("data-ready", "1");
})();
