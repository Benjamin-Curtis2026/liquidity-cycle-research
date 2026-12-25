/* Liquidity Cycle Research: interactive charts, tables, tabs, and tools.
   Charts are described by JSON specs that the Python build writes into each page. */
(function () {
  'use strict';

  var root = document.documentElement;
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---------------------------------------------------------------------------
  // Theme
  // ---------------------------------------------------------------------------
  function currentTheme() { return root.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'; }
  function setTheme(t) {
    root.setAttribute('data-theme', t);
    try { localStorage.setItem('lcr-theme', t); } catch (e) { /* storage unavailable */ }
    var btn = document.querySelector('.theme-toggle');
    if (btn) btn.setAttribute('aria-label', t === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
    rerenderAll();
  }

  function palette() {
    var cs = getComputedStyle(root);
    var g = function (n) { return cs.getPropertyValue(n).trim(); };
    var P = {
      ink: g('--ink'), muted: g('--muted'), faint: g('--faint'), rule: g('--rule'), grid: g('--grid'),
      surface: g('--surface'), expand: g('--expand'), contract: g('--contract'), band: g('--band'),
      pos: g('--div-pos'), neg: g('--div-neg'), mid: g('--div-mid'), seqLo: g('--seq-lo'), seqHi: g('--seq-hi'),
      font: g('--font-ui') || 'system-ui, sans-serif'
    };
    for (var i = 1; i <= 8; i++) P['s' + i] = g('--s' + i);
    return P;
  }
  function col(key, P, fallback) {
    if (!key) return fallback;
    if (key.charAt(0) === '#' || key.indexOf('rgb') === 0) return key;
    return P[key] || fallback;
  }
  function alpha(hex, a) {
    var h = hex.replace('#', '');
    if (h.length === 3) h = h.split('').map(function (c) { return c + c; }).join('');
    var n = parseInt(h, 16);
    return 'rgba(' + (n >> 16 & 255) + ',' + (n >> 8 & 255) + ',' + (n & 255) + ',' + a + ')';
  }

  // ---------------------------------------------------------------------------
  // Number and date formats
  // ---------------------------------------------------------------------------
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function fmtDate(v) {
    var d = typeof v === 'number' ? new Date(v) : new Date(String(v) + 'T00:00:00');
    if (isNaN(d)) return String(v);
    return MONTHS[d.getMonth()] + ' ' + d.getDate() + ', ' + d.getFullYear();
  }
  function grp(x, dp) {
    return Number(x).toLocaleString('en-US', { minimumFractionDigits: dp, maximumFractionDigits: dp });
  }
  function trim(x) {
    var a = Math.abs(x);
    var s = a >= 10 ? x.toFixed(0) : a >= 1 ? x.toFixed(1) : x.toFixed(2);
    return s.indexOf('.') >= 0 ? s.replace(/\.?0+$/, '') : s;
  }
  function fmt(kind, v, axis) {
    if (v === null || v === undefined || isNaN(v)) return '–';
    var a = Math.abs(v);
    if (axis) {
      switch (kind) {
        case 'pct': case 'pctS': case 'pct0': case 'pct1': return trim(v * 100) + '%';
        case 'rate': return trim(v) + '%';
        case 'pp': return trim(v);
        case 'bn': return a >= 1000 ? '$' + trim(v / 1000) + 'tn' : '$' + grp(v, 0) + 'bn';
        case 'usd': return '$' + (a >= 1000 ? grp(v, 0) : trim(v));
        case 'x': return trim(v) + 'x';
        case 'r': case 'num2': case 'num1': case 'num': return a >= 1000 ? grp(v, 0) : trim(v);
        case 'week': case 'int': case 'idx': return grp(v, 0);
        case 'price': return a >= 1000 ? grp(v, 0) : trim(v);
      }
    }
    switch (kind) {
      case 'week': return grp(v, 0);
      case 'pct1': return (v * 100).toFixed(1) + '%';
      case 'pct': return (v * 100).toFixed(axis ? 0 : 1) + '%';
      case 'pctS': return (v > 0 ? '+' : '') + (v * 100).toFixed(axis ? 0 : 1) + '%';
      case 'pct0': return (v * 100).toFixed(0) + '%';
      case 'rate': return v.toFixed(axis ? 1 : 2) + '%';
      case 'pp': return (v > 0 && !axis ? '+' : '') + v.toFixed(axis ? 1 : 2) + (axis ? '' : ' pp');
      case 'bn': return a >= 1000 ? '$' + (v / 1000).toFixed(axis ? 1 : 2) + 'tn' : '$' + grp(v, 0) + 'bn';
      case 'usd': return '$' + grp(v, a >= 100 ? 0 : 2);
      case 'price': return grp(v, a >= 1000 || (axis && a >= 10) ? 0 : a >= 1 ? 2 : 4);
      case 'idx': return grp(v, 0);
      case 'x': return v.toFixed(axis ? 1 : 2) + 'x';
      case 'int': return grp(v, 0);
      case 'num2': return v.toFixed(2);
      case 'num1': return v.toFixed(1);
      case 'r': return (v > 0 ? '+' : '') + v.toFixed(2);
      default: return a >= 1000 ? grp(v, 0) : a >= 10 ? v.toFixed(axis ? 0 : 1) : v.toFixed(2);
    }
  }

  // ---------------------------------------------------------------------------
  // Chart registry
  // ---------------------------------------------------------------------------
  var registry = [];

  function baseText(P) {
    return { color: P.muted, fontFamily: P.font, fontSize: 12 };
  }
  // Axis titles sit in fixed gutters: 18px on the left for the vertical axis, 18px at the bottom for the horizontal one
  var AX = 18;
  function axisTitles(P, xLabel, ys) {
    var font = '500 12px ' + P.font, out = [];
    ys.forEach(function (y) {
      if (y.text) out.push({ type: 'text', silent: true, x: 9, y: y.mid, rotation: Math.PI / 2,
        style: { text: y.text, fill: P.muted, font: font, align: 'center', verticalAlign: 'middle' } });
    });
    if (xLabel) out.push({ type: 'text', silent: true, left: 'center', bottom: 1, style: { text: xLabel, fill: P.muted, font: font } });
    return out;
  }
  function tooltipBase(P) {
    return {
      backgroundColor: P.surface, borderColor: P.rule, borderWidth: 1, padding: [8, 10],
      textStyle: { color: P.ink, fontFamily: P.font, fontSize: 12 },
      extraCssText: 'box-shadow:0 4px 16px rgba(0,0,0,.12);border-radius:8px;'
    };
  }
  function dot(c) {
    return '<span style="display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:6px;background:' + c + '"></span>';
  }
  function row(c, name, val) {
    return '<div style="display:flex;justify-content:space-between;gap:16px"><span>' + dot(c) + name +
      '</span><span style="font-variant-numeric:tabular-nums;font-weight:600">' + val + '</span></div>';
  }

  // Rough height a wrapped legend needs at a given chart width
  function legendHeight(names, width) {
    if (names.length < 2) return 0;
    var need = names.reduce(function (a, n) { return a + String(n).length * 6.6 + 34; }, 0);
    return Math.ceil(need / Math.max(200, width - 24)) * 22 + 8;
  }

  // ---------------------------------------------------------------------------
  // Time series
  // ---------------------------------------------------------------------------
  var RANGE_YEARS = { '6M': 0.5, '1Y': 1, '2Y': 2, '3Y': 3, '5Y': 5, '10Y': 10, '20Y': 20, '50Y': 50 };

  function lastDate(spec) {
    var end = '';
    spec.panels.forEach(function (p) {
      p.series.forEach(function (s) {
        if (s.data.length) { var t = s.data[s.data.length - 1][0]; if (t > end) end = t; }
      });
    });
    return end;
  }
  function rangeStart(spec, range) {
    var yrs = RANGE_YEARS[range];
    if (!yrs) return null;
    var end = new Date(lastDate(spec) + 'T00:00:00');
    end.setDate(end.getDate() - Math.round(yrs * 365.25));
    return end.toISOString().slice(0, 10);
  }

  function tsOption(spec, P, el, range) {
    var start = spec.numericX ? null : rangeStart(spec, range);
    var H = el.clientHeight || spec.height || 320;
    var named = 0;
    spec.panels.forEach(function (p) { p.series.forEach(function (s) { if (s.name && s.name.indexOf('__') !== 0) named++; }); });
    var selfLabeled = spec.panels.length > 1 && spec.panels.every(function (p) {
      return p.title && p.series.filter(function (s) { return s.type !== 'band'; }).length <= 1;
    });
    var showLegend = named > 1 && !selfLabeled;
    var legendNames = [];
    spec.panels.forEach(function (p) { p.series.forEach(function (s) { if (s.name && s.name.indexOf('__') !== 0) legendNames.push(s.name); }); });
    var legendH = showLegend ? legendHeight(legendNames, el.clientWidth || 600) : 8;
    var titled = spec.panels.map(function (p) { return p.title ? 30 : 0; });
    var gap = 26, bottom = 6 + AX, n = spec.panels.length, axisText = [];
    var W = spec.panels.reduce(function (a, p) { return a + (p.weight || 1); }, 0);
    var avail = H - legendH - bottom - titled.reduce(function (a, b) { return a + b; }, 0) - gap * (n - 1);
    var grids = [], xAxes = [], yAxes = [], series = [], titles = [], top = legendH;
    var fmtBySeries = [], bandLookup = {}, legendData = [];
    var slot = 0;

    spec.panels.forEach(function (p, i) {
      top += titled[i];
      var h = Math.max(60, avail * (p.weight || 1) / W);
      grids.push({ left: 8 + AX, right: 20, top: top, height: h, containLabel: true });
      axisText.push({ text: p.yLabel, mid: top + (h - (i === n - 1 ? 20 : 0)) / 2 });
      if (p.title) titles.push({ text: p.title, left: 8 + AX, top: top - 28, textStyle: { fontSize: 12, fontWeight: 600, color: P.muted, fontFamily: P.font } });
      top += h + gap;
      var last = i === n - 1;
      xAxes.push({
        type: spec.numericX ? 'value' : 'time', gridIndex: i, scale: !!spec.numericX,
        axisLine: { lineStyle: { color: P.rule } }, axisTick: { show: false },
        axisLabel: { show: last, color: P.muted, fontFamily: P.font, hideOverlap: true,
          formatter: spec.numericX ? function (v) { return fmt(spec.xFmt || 'int', v, true); } : undefined },
        splitLine: { show: false }, min: start || undefined
      });
      if (spec.xAxis) {
        xAxes[i].min = spec.xAxis.min; xAxes[i].max = spec.xAxis.max; xAxes[i].interval = spec.xAxis.step; xAxes[i].axisLabel.showMaxLabel = false;
      }
      yAxes.push({
        type: p.log ? 'log' : 'value', gridIndex: i, scale: !p.log && p.min === null && p.max === null,
        min: p.min === null ? undefined : p.min, max: p.max === null ? undefined : p.max,
        axisLabel: { color: P.muted, fontFamily: P.font, formatter: function (v) { return fmt(p.fmt, v, true); } },
        splitLine: { lineStyle: { color: P.grid } }, axisLine: { show: false }, axisTick: { show: false }
      });

      var firstLine = null, pLo = Infinity, pHi = -Infinity;
      p.series.forEach(function (s) {
        var data = start ? s.data.filter(function (d) { return d[0] >= start; }) : s.data.slice();
        if (!data.length) return;
        if (s.type !== 'band' && !spec.rebase) data.forEach(function (d) { if (d[1] !== null && (!p.log || d[1] > 0)) { if (d[1] < pLo) pLo = d[1]; if (d[1] > pHi) pHi = d[1]; } });
        var c = col(s.color, P, P['s' + ((slot % 8) + 1)]);
        if (s.type !== 'band') slot++;
        if (spec.rebase && s.type === 'line') {
          var base = null;
          for (var k = 0; k < data.length; k++) { if (data[k][1] !== null) { base = data[k][1]; break; } }
          if (base) data = data.map(function (d) { return [d[0], d[1] === null ? null : 100 * d[1] / base]; });
        }
        if (s.type === 'band') {
          var key = '__band' + series.length;
          bandLookup[key] = { name: s.name, color: c, fmt: p.fmt, map: {} };
          data.forEach(function (d) { bandLookup[key].map[d[0]] = [d[1], d[2]]; });
          series.push({ type: 'line', name: key + 'lo', xAxisIndex: i, yAxisIndex: i, stack: key, symbol: 'none',
            lineStyle: { opacity: 0 }, data: data.map(function (d) { return [d[0], d[1]]; }), silent: true, z: 1 });
          series.push({ type: 'line', name: key, xAxisIndex: i, yAxisIndex: i, stack: key, symbol: 'none',
            lineStyle: { opacity: 0 }, areaStyle: { color: alpha(c, 0.18) }, silent: true, z: 1,
            data: data.map(function (d) { return [d[0], d[2] - d[1]]; }) });
          fmtBySeries.push(p.fmt, p.fmt);
          legendData.push({ name: key, itemStyle: { color: alpha(c, 0.35) } });
          return;
        }
        var ser;
        if (s.type === 'scatter') {
          ser = { type: 'scatter', name: s.name, xAxisIndex: i, yAxisIndex: i, data: data, symbolSize: s.size || 9,
            itemStyle: { color: c, borderColor: P.surface, borderWidth: 1.5 }, z: 5 };
        } else {
          ser = { type: 'line', name: s.name, xAxisIndex: i, yAxisIndex: i, data: data, showSymbol: !!s.symbols, symbol: 'circle',
            symbolSize: 6, connectNulls: false, step: s.step ? 'end' : false,
            lineStyle: { width: s.width || 2, color: c, type: s.dash ? 'dashed' : 'solid' }, itemStyle: { color: c },
            emphasis: { focus: 'none', lineStyle: { width: s.width || 2 } }, z: 3 };
          if (s.area) ser.areaStyle = { color: alpha(c, 0.12) };
          if (!firstLine) firstLine = ser;
        }
        series.push(ser);
        fmtBySeries.push(p.fmt);
        if (s.name && s.name.indexOf('__') !== 0) legendData.push(s.name);
      });

      var host = firstLine || series[series.length - 1];
      if (!host) return;
      var bands = start ? p.bands.filter(function (b) { return b[1] >= start; }).map(function (b) { return [b[0] < start ? start : b[0], b[1], b[2], b[3]]; }) : p.bands;
      if (bands.length) {
        var spanMs = new Date(lastDate(spec)) - new Date(start || p.series[0].data[0][0]) || 1;
        host.markArea = { silent: true, itemStyle: { color: P.band }, data: bands.map(function (b) {
          var from = { xAxis: b[0] };
          if (b[2]) from.itemStyle = { color: alpha(col(b[2], P, P.muted), 0.16) };
          if (b[3] && (new Date(b[1]) - new Date(b[0])) / spanMs * (el.clientWidth - 90) > 17) { from.name = b[3]; from.label = { show: true, position: 'insideTop', color: P.ink, fontSize: 11, fontWeight: 600, fontFamily: P.font }; }
          return [from, { xAxis: b[1] }];
        }) };
      }
      var ml = [];
      // Keep labels of nearby level lines from overlapping: the lower of two close
      // lines puts its label under the line; a third close line goes unlabeled.
      var hs = (p.hlines || []).slice().sort(function (a, b) { return b.y - a.y; });
      (p.hlines || []).forEach(function (h) { if (h.y < pLo) pLo = h.y; if (h.y > pHi) pHi = h.y; });
      var tr = function (v) { return p.log ? Math.log(Math.max(v, 1e-12)) : v; };
      var span = isFinite(pLo) && isFinite(pHi) && pHi > pLo ? tr(pHi) - tr(pLo) : 0;
      var prev = null, prevPos = null;
      hs.forEach(function (h) {
        var end = h.pos === 'start' ? 'Start' : 'End';
        var pos = 'inside' + end + 'Top', show = !!h.label;
        if (prev && span && Math.abs(tr(prev.y) - tr(h.y)) / span < 0.07) {
          if (prevPos === 'inside' + end + 'Top') pos = 'inside' + end + 'Bottom'; else show = false;
        }
        if (show) { prev = h; prevPos = pos; }
        ml.push({ yAxis: h.y, label: { show: show, formatter: h.label || '', position: pos, color: P.muted, fontSize: 11, fontFamily: P.font }, lineStyle: { color: h.color ? col(h.color, P, P.muted) : P.faint, type: 'dashed', width: 1 } });
      });
      (p.vlines || []).forEach(function (v) {
        ml.push({ xAxis: v.x, label: { formatter: v.label || '', position: 'insideStartTop', color: P.muted, fontSize: 11, fontFamily: P.font }, lineStyle: { color: P.faint, type: 'dashed', width: 1 } });
      });
      if (ml.length) host.markLine = { silent: true, symbol: 'none', data: ml, animation: false };
    });

    var legend = showLegend || (Object.keys(bandLookup).length && !selfLabeled) ? {
      top: 0, left: 6, icon: 'roundRect', itemWidth: 14, itemHeight: 4, itemGap: 14,
      textStyle: baseText(P), data: legendData,
      formatter: function (name) { return bandLookup[name] ? bandLookup[name].name : name; }
    } : { show: false };

    var tooltip = Object.assign(tooltipBase(P), {
      trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: P.faint, width: 1 }, label: { show: false } },
      formatter: function (params) {
        if (!params.length) return '';
        var head = spec.numericX ? (spec.xFmt === 'week' ? 'Week ' + Math.round(params[0].axisValue) : fmt(spec.xFmt || 'int', params[0].axisValue)) : fmtDate(params[0].axisValue);
        var out = '<div style="margin-bottom:4px;color:' + P.muted + '">' + head + '</div>';
        params.forEach(function (q) {
          var name = q.seriesName;
          if (name.slice(-2) === 'lo' && bandLookup[name.slice(0, -2)]) return;
          var v = Array.isArray(q.value) ? q.value[1] : q.value;
          if (bandLookup[name]) {
            var b = bandLookup[name], d = Array.isArray(q.value) ? q.value[0] : null;
            var key = typeof d === 'number' ? new Date(d).toISOString().slice(0, 10) : d;
            var lohi = b.map[key];
            if (lohi) out += row(b.color, b.name, fmt(b.fmt, lohi[0]) + ' – ' + fmt(b.fmt, lohi[1]));
            return;
          }
          if (v === null || v === undefined) return;
          var label = Array.isArray(q.value) && q.value.length > 2 ? ' (' + q.value[2] + ')' : '';
          out += row(q.color, name + label, fmt(fmtBySeries[q.seriesIndex], v));
        });
        return out;
      }
    });

    return {
      animation: !reduceMotion, animationDuration: 300, textStyle: { fontFamily: P.font },
      title: titles, legend: legend, tooltip: tooltip, grid: grids, xAxis: xAxes, yAxis: yAxes, series: series,
      graphic: axisTitles(P, spec.xLabel, axisText),
      axisPointer: { link: [{ xAxisIndex: 'all' }] }
    };
  }

  // ---------------------------------------------------------------------------
  // Bars, heatmaps, scatter
  // ---------------------------------------------------------------------------
  function barOption(spec, P, el) {
    var narrow = (el.clientWidth || 600) < 420;
    var multi = spec.series.length > 1;
    var catAxis = { type: 'category', data: spec.categories, axisLine: { lineStyle: { color: P.rule } }, axisTick: { show: false },
      axisLabel: { color: P.muted, fontFamily: P.font, interval: spec.categories.length > 12 && !spec.horizontal ? 'auto' : 0, hideOverlap: !spec.horizontal, width: spec.horizontal ? (narrow ? 104 : 180) : 110, overflow: spec.horizontal && narrow ? 'break' : 'truncate', fontSize: spec.horizontal && narrow ? 11 : 12 } };
    var valAxis = { type: 'value', min: spec.min === null ? undefined : spec.min, max: spec.max === null ? undefined : spec.max,
      splitNumber: spec.horizontal && narrow ? 3 : 5,
      axisLabel: { color: P.muted, fontFamily: P.font, hideOverlap: true, formatter: function (v) { return fmt(spec.fmt, v, true); } },
      splitLine: { lineStyle: { color: P.grid } } };
    if (spec.horizontal) catAxis.inverse = true;
    var series = spec.series.map(function (s, i) {
      var c = col(s.color, P, P['s' + (i % 8 + 1)]);
      return {
        type: 'bar', name: s.name, stack: spec.stacked ? 'a' : undefined, barMaxWidth: 26, barGap: '12%',
        data: s.data.map(function (v) {
          var cc = spec.signColors ? (v >= 0 ? P.expand : P.contract) : c;
          return { value: v, itemStyle: { color: cc, borderRadius: spec.horizontal ? (v >= 0 ? [0, 3, 3, 0] : [3, 0, 0, 3]) : (v >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3]) } };
        }),
        itemStyle: { color: c },
        label: spec.labels ? { show: true, position: spec.horizontal ? 'right' : 'top', color: P.muted, fontSize: 11, fontFamily: P.font,
          formatter: function (q) { return fmt(spec.fmt, q.value); } } : { show: false },
        markLine: spec.hlines.length && i === 0 ? { silent: true, symbol: 'none', animation: false,
          data: spec.hlines.map(function (h) { var o = { label: { formatter: h.label || '', color: P.muted, fontSize: 11, position: spec.horizontal ? 'start' : 'end' }, lineStyle: { color: P.faint, type: 'dashed' } }; o[spec.horizontal ? 'xAxis' : 'yAxis'] = h.y; return o; }) } : undefined
      };
    });
    var top = (multi ? legendHeight(spec.series.map(function (s) { return s.name; }), el.clientWidth || 600) + 4 : 12) + (spec.labels && !spec.horizontal ? 16 : 0) + (spec.horizontal && spec.hlines.length ? 8 : 0);
    return {
      animation: !reduceMotion, animationDuration: 300, textStyle: { fontFamily: P.font },
      legend: multi ? { top: 0, left: 6, icon: 'roundRect', itemWidth: 12, itemHeight: 8, textStyle: baseText(P) } : { show: false },
      graphic: axisTitles(P, spec.xLabel, [{ text: spec.yLabel, mid: top + ((el.clientHeight || spec.height) - top - 28 - AX) / 2 }]),
      grid: { left: 8 + AX, right: spec.labels && spec.horizontal ? 56 : 20, top: top, bottom: 8 + AX, containLabel: true },
      tooltip: Object.assign(tooltipBase(P), { trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: alpha(P.ink.length === 7 ? P.ink : '#888888', 0.05) } },
        formatter: function (params) {
          var out = '<div style="margin-bottom:4px;color:' + P.muted + '">' + params[0].axisValue + '</div>';
          params.forEach(function (q) { out += row(q.color, q.seriesName, fmt(spec.fmt, q.value)); });
          return out;
        } }),
      xAxis: spec.horizontal ? valAxis : catAxis, yAxis: spec.horizontal ? catAxis : valAxis, series: series
    };
  }

  function heatOption(spec, P, el) {
    var H = el.clientHeight || spec.height;
    var cells = spec.x.length * spec.y.length;
    return {
      animation: false, textStyle: { fontFamily: P.font },
      grid: { left: 8 + AX, right: 12, top: 8, bottom: 48 + AX, containLabel: true },
      graphic: axisTitles(P, null, [{ text: spec.yLabel, mid: (H - 48 - AX) / 2 }]).concat(spec.xLabel ? [{ type: 'text', silent: true, left: 'center', bottom: 44,
        style: { text: spec.xLabel, fill: P.muted, font: '500 12px ' + P.font } }] : []),
      tooltip: Object.assign(tooltipBase(P), { trigger: 'item', formatter: function (q) {
        return '<div style="color:' + P.muted + '">' + spec.y[q.value[1]] + ', ' + spec.x[q.value[0]] + '</div><div style="font-weight:600">' + fmt(spec.fmt, q.value[2]) + '</div>';
      } }),
      xAxis: { type: 'category', data: spec.x, axisLabel: { color: P.muted, fontFamily: P.font, interval: 0, rotate: spec.x.length > 8 && spec.x[0].length > 4 ? 35 : 0 }, axisTick: { show: false }, axisLine: { show: false }, splitArea: { show: false } },
      yAxis: { type: 'category', data: spec.y, inverse: true, axisLabel: { color: P.muted, fontFamily: P.font }, axisTick: { show: false }, axisLine: { show: false } },
      visualMap: { min: spec.min, max: spec.max, calculable: false, orient: 'horizontal', left: 'center', bottom: 0, itemHeight: 140, itemWidth: 10,
        text: [fmt(spec.fmt, spec.max), fmt(spec.fmt, spec.min)], textStyle: baseText(P),
        inRange: { color: spec.diverging ? [P.neg, P.mid, P.pos] : [P.seqLo, P.seqHi] } },
      series: [{ type: 'heatmap', itemStyle: { borderColor: P.surface, borderWidth: 2, borderRadius: 3 },
        data: spec.data.map(function (d) {
          var mid = (spec.max + spec.min) / 2, half = (spec.max - spec.min) / 2 || 1;
          var strong = Math.abs((d[2] - (spec.diverging ? mid : spec.min)) / (spec.diverging ? half : 2 * half)) > 0.55;
          return { value: d, label: { color: strong ? '#ffffff' : P.ink } };
        }),
        label: { show: cells <= 160 && ((el.clientWidth || 600) - 110) / spec.x.length > 29, fontSize: 10, fontFamily: P.font,
          formatter: function (q) { return fmt(spec.fmt, q.value[2], spec.fmt !== 'pct1'); } },
        emphasis: { itemStyle: { borderColor: P.ink, borderWidth: 1 } } }]
    };
  }

  function scatterOption(spec, P, el) {
    var sTop = spec.series.length > 1 ? 34 : 14, sH = el.clientHeight || spec.height;
    var series = spec.series.map(function (s, i) {
      var c = col(s.color, P, P['s' + (i % 8 + 1)]);
      return { type: 'scatter', name: s.name, data: s.data, symbolSize: s.size || 11,
        itemStyle: { color: c, borderColor: P.surface, borderWidth: 1.5 },
        label: s.labels ? { show: true, position: 'right', color: P.muted, fontSize: 11, fontFamily: P.font, formatter: function (q) { return q.value[2] || ''; } } : { show: false } };
    });
    return {
      animation: !reduceMotion, textStyle: { fontFamily: P.font },
      legend: spec.series.length > 1 ? { top: 0, left: 6, textStyle: baseText(P) } : { show: false },
      grid: { left: 8 + AX, right: 28, top: sTop, bottom: 8 + AX, containLabel: true },
      graphic: axisTitles(P, spec.xName, [{ text: spec.yName, mid: sTop + (sH - sTop - 28 - AX) / 2 }]),
      tooltip: Object.assign(tooltipBase(P), { trigger: 'item', formatter: function (q) {
        return '<div style="font-weight:600;margin-bottom:2px">' + (q.value[2] || q.seriesName) + '</div>' +
          row(q.color, spec.xName, fmt(spec.xFmt, q.value[0])) + row(q.color, spec.yName, fmt(spec.yFmt, q.value[1]));
      } }),
      xAxis: { type: 'value', scale: true,
        axisLabel: { color: P.muted, formatter: function (v) { return fmt(spec.xFmt, v, true); } }, splitLine: { lineStyle: { color: P.grid } } },
      yAxis: { type: 'value', scale: true,
        axisLabel: { color: P.muted, formatter: function (v) { return fmt(spec.yFmt, v, true); } }, splitLine: { lineStyle: { color: P.grid } } },
      series: series
    };
  }

  // ---------------------------------------------------------------------------
  // CSV export of whatever a chart is showing
  // ---------------------------------------------------------------------------
  function specToCsv(spec) {
    var lines = [];
    if (spec.kind === 'timeseries') {
      var cols = [], map = {};
      spec.panels.forEach(function (p) {
        p.series.forEach(function (s) {
          if (s.type === 'band') { cols.push(s.name + ' (low)', s.name + ' (high)'); }
          else cols.push(s.name);
          s.data.forEach(function (d) {
            map[d[0]] = map[d[0]] || {};
            if (s.type === 'band') { map[d[0]][s.name + ' (low)'] = d[1]; map[d[0]][s.name + ' (high)'] = d[2]; }
            else map[d[0]][s.name] = d[1];
          });
        });
      });
      lines.push(['x'].concat(cols).join(','));
      Object.keys(map).sort(function (a, b) { return isNaN(a) ? (a < b ? -1 : 1) : a - b; }).forEach(function (k) {
        lines.push([k].concat(cols.map(function (c) { var v = map[k][c]; return v === undefined || v === null ? '' : v; })).join(','));
      });
    } else if (spec.kind === 'bars') {
      lines.push(['category'].concat(spec.series.map(function (s) { return s.name; })).join(','));
      spec.categories.forEach(function (c, i) {
        lines.push(['"' + c + '"'].concat(spec.series.map(function (s) { return s.data[i] === null ? '' : s.data[i]; })).join(','));
      });
    } else if (spec.kind === 'heatmap') {
      lines.push(['row', 'column', 'value'].join(','));
      spec.data.forEach(function (d) { lines.push(['"' + spec.y[d[1]] + '"', '"' + spec.x[d[0]] + '"', d[2]].join(',')); });
    } else if (spec.kind === 'scatter') {
      lines.push(['series', 'label', spec.xName, spec.yName].map(function (h) { return '"' + h + '"'; }).join(','));
      spec.series.forEach(function (s) { s.data.forEach(function (d) { lines.push(['"' + s.name + '"', '"' + (d[2] || '') + '"', d[0], d[1]].join(',')); }); });
    }
    return lines.join('\n');
  }
  function download(name, text) {
    var blob = new Blob([text], { type: 'text/csv' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }
  function slug(s) { return String(s || 'chart').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }

  // ---------------------------------------------------------------------------
  // Figure controller
  // ---------------------------------------------------------------------------
  function Figure(fig) {
    this.fig = fig;
    this.el = fig.querySelector('.chart');
    this.controls = fig.querySelector('.fig-controls');
    this.titleEl = fig.querySelector('.fig-title');
    this.subEl = fig.querySelector('.fig-sub');
    var raw = document.getElementById(fig.getAttribute('data-chart'));
    this.root = JSON.parse(raw.textContent);
    this.variant = this.root.kind === 'variants' ? this.root.default : null;
    this.range = null;
    this.inst = null;
    this.buildControls();
  }
  Figure.prototype.spec = function () {
    return this.root.kind === 'variants' ? this.root.options[this.variant] : this.root;
  };
  Figure.prototype.buildControls = function () {
    var self = this;
    this.controls.innerHTML = '';
    if (this.root.kind === 'variants') {
      var wrap = document.createElement('label');
      wrap.className = 'select-wrap';
      var lab = document.createElement('span');
      lab.className = 'sr-only';
      lab.textContent = this.root.label;
      var sel = document.createElement('select');
      Object.keys(this.root.options).forEach(function (k) {
        var o = document.createElement('option');
        o.value = k; o.textContent = k;
        if (k === self.variant) o.selected = true;
        sel.appendChild(o);
      });
      sel.addEventListener('change', function () { self.variant = sel.value; self.range = null; self.buildRanges(); self.render(); });
      wrap.appendChild(lab); wrap.appendChild(sel);
      this.controls.appendChild(wrap);
    }
    this.rangeHost = document.createElement('div');
    this.rangeHost.className = 'seg';
    this.controls.appendChild(this.rangeHost);
    var dl = document.createElement('button');
    dl.type = 'button'; dl.className = 'icon-btn'; dl.title = 'Download data as CSV';
    dl.setAttribute('aria-label', 'Download chart data as CSV');
    dl.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="M12 4v11m0 0l-4-4m4 4l4-4M5 19h14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    dl.addEventListener('click', function () {
      var s = self.spec();
      download(slug(s.title) + '.csv', specToCsv(s));
    });
    this.controls.appendChild(dl);
    this.buildRanges();
  };
  Figure.prototype.buildRanges = function () {
    var self = this, spec = this.spec();
    this.rangeHost.innerHTML = '';
    if (spec.kind !== 'timeseries' || !spec.ranges || !spec.ranges.length) { this.rangeHost.hidden = true; return; }
    this.rangeHost.hidden = false;
    // Offer only ranges shorter than the data
    var first = '9999', last = lastDate(spec);
    spec.panels.forEach(function (p) { p.series.forEach(function (s) { if (s.data.length && s.data[0][0] < first) first = s.data[0][0]; }); });
    var spanYears = (new Date(last) - new Date(first)) / (365.25 * 864e5);
    var opts = spec.ranges.filter(function (r) { return r === 'All' || RANGE_YEARS[r] < spanYears * 0.9; });
    if (!this.range || opts.indexOf(this.range) < 0) this.range = opts.indexOf(spec.range) >= 0 ? spec.range : 'All';
    opts.forEach(function (r) {
      var b = document.createElement('button');
      b.type = 'button'; b.textContent = r;
      b.setAttribute('aria-pressed', r === self.range ? 'true' : 'false');
      b.addEventListener('click', function () {
        self.range = r;
        Array.prototype.forEach.call(self.rangeHost.children, function (c) { c.setAttribute('aria-pressed', c === b ? 'true' : 'false'); });
        self.render();
      });
      self.rangeHost.appendChild(b);
    });
  };
  Figure.prototype.render = function () {
    var spec = this.spec(), P = palette();
    if (this.titleEl && spec.title) this.titleEl.textContent = spec.title;
    if (this.subEl) {
      var sub = spec.subtitle || '';
      if (this.subEl.textContent !== sub) this.subEl.textContent = sub;   // leave a definition link in place
      this.subEl.hidden = !sub;
    }
    if (spec.height) this.el.style.height = spec.height + 'px';
    if (this.inst) this.inst.dispose();
    this.inst = echarts.init(this.el, null, { renderer: 'canvas' });
    var opt;
    if (spec.kind === 'timeseries') opt = tsOption(spec, P, this.el, this.range);
    else if (spec.kind === 'bars') opt = barOption(spec, P, this.el);
    else if (spec.kind === 'heatmap') opt = heatOption(spec, P, this.el);
    else if (spec.kind === 'scatter') opt = scatterOption(spec, P, this.el);
    if (opt) this.inst.setOption(opt, true);
  };

  function renderVisible() {
    if (typeof echarts === 'undefined') return;
    var figs = document.querySelectorAll('figure.fig[data-chart]');
    if (!('IntersectionObserver' in window)) {
      Array.prototype.forEach.call(figs, function (f) { var F = new Figure(f); registry.push(F); F.render(); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting && !e.target._fig) {
          var F = new Figure(e.target);
          e.target._fig = F;
          registry.push(F);
          F.render();
          io.unobserve(e.target);
        }
      });
    }, { rootMargin: '300px 0px' });
    Array.prototype.forEach.call(figs, function (f) { io.observe(f); });
  }
  function rerenderAll() {
    registry.forEach(function (F) { F.render(); });
    toolRenderers.forEach(function (fn) { fn(); });
  }
  var resizeTimer, lastWidth = window.innerWidth;
  window.addEventListener('resize', function () {
    if (window.innerWidth === lastWidth) return;  // mobile toolbars change height only
    lastWidth = window.innerWidth;
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      registry.forEach(function (F) {
        if (!F.inst) return;
        F.render();
      });
    }, 150);
  });

  // ---------------------------------------------------------------------------
  // Sortable tables
  // ---------------------------------------------------------------------------
  function initTables() {
    Array.prototype.forEach.call(document.querySelectorAll('table.sortable'), function (table) {
      var heads = table.querySelectorAll('thead th');
      Array.prototype.forEach.call(heads, function (th, idx) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'th-sort';
        btn.innerHTML = th.innerHTML + '<span class="sort-ind" aria-hidden="true"></span>';
        th.innerHTML = '';
        th.appendChild(btn);
        th.setAttribute('aria-sort', 'none');
        btn.addEventListener('click', function () {
          var dir = th.getAttribute('aria-sort') === 'descending' ? 'ascending' : 'descending';
          Array.prototype.forEach.call(heads, function (h) { h.setAttribute('aria-sort', 'none'); });
          th.setAttribute('aria-sort', dir);
          var body = table.tBodies[0];
          var rows = Array.prototype.slice.call(body.rows);
          rows.sort(function (a, b) {
            var x = a.cells[idx], y = b.cells[idx];
            var xv = x.getAttribute('data-v'), yv = y.getAttribute('data-v');
            var xn = xv === null || xv === '' ? NaN : parseFloat(xv), yn = yv === null || yv === '' ? NaN : parseFloat(yv);
            var r;
            if (!isNaN(xn) || !isNaN(yn)) {
              if (isNaN(xn)) return 1;
              if (isNaN(yn)) return -1;
              r = xn - yn;
            } else r = x.textContent.localeCompare(y.textContent);
            return dir === 'ascending' ? r : -r;
          });
          rows.forEach(function (r) { body.appendChild(r); });
        });
      });
    });
  }

  function initCollapsible() {
    Array.prototype.forEach.call(document.querySelectorAll('.tbl[data-collapse]'), function (box) {
      var n = box.querySelector('tbody').rows.length;
      var keep = parseInt(box.getAttribute('data-collapse'), 10);
      box.classList.add('collapsed');
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'tbl-more';
      btn.setAttribute('aria-expanded', 'false');
      btn.textContent = 'Show all ' + n + ' rows';
      btn.addEventListener('click', function () {
        var open = box.classList.toggle('collapsed') === false;
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        btn.textContent = open ? 'Show first ' + keep + ' rows' : 'Show all ' + n + ' rows';
        if (!open && box.getBoundingClientRect().top < 0) box.scrollIntoView({ block: 'start' });
      });
      box.appendChild(btn);
    });
  }

  // ---------------------------------------------------------------------------
  // Tabs and filters
  // ---------------------------------------------------------------------------
  function initTabs() {
    Array.prototype.forEach.call(document.querySelectorAll('[role="tablist"]'), function (list) {
      var tabs = Array.prototype.slice.call(list.querySelectorAll('[role="tab"]'));
      function select(tab, focus) {
        tabs.forEach(function (t) {
          var on = t === tab;
          t.setAttribute('aria-selected', on ? 'true' : 'false');
          t.tabIndex = on ? 0 : -1;
          var panel = document.getElementById(t.getAttribute('aria-controls'));
          if (panel) panel.hidden = !on;
        });
        if (focus) tab.focus();
        registry.forEach(function (F) { if (F.inst) F.inst.resize(); });
      }
      tabs.forEach(function (t, i) {
        t.addEventListener('click', function () { select(t); });
        t.addEventListener('keydown', function (e) {
          var j = null;
          if (e.key === 'ArrowRight') j = (i + 1) % tabs.length;
          if (e.key === 'ArrowLeft') j = (i - 1 + tabs.length) % tabs.length;
          if (e.key === 'Home') j = 0;
          if (e.key === 'End') j = tabs.length - 1;
          if (j !== null) { e.preventDefault(); select(tabs[j], true); }
        });
      });
    });
  }
  function initFilters() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-filter-group]'), function (group) {
      var target = document.querySelector(group.getAttribute('data-filter-group'));
      if (!target) return;
      var chips = group.querySelectorAll('button[data-filter]');
      Array.prototype.forEach.call(chips, function (chip) {
        chip.addEventListener('click', function () {
          var f = chip.getAttribute('data-filter');
          Array.prototype.forEach.call(chips, function (c) { c.setAttribute('aria-pressed', c === chip ? 'true' : 'false'); });
          Array.prototype.forEach.call(target.children, function (card) {
            card.hidden = !(f === 'all' || card.getAttribute('data-topic') === f);
          });
        });
      });
    });
  }

  // ---------------------------------------------------------------------------
  // Tools
  // ---------------------------------------------------------------------------
  var toolRenderers = [];
  function dataUrl(path) { return (document.body.getAttribute('data-root') || '') + path; }
  function getJSON(path) {
    return fetch(dataUrl(path)).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }
  function stat(label, value, note, tone) {
    return '<div class="metric"><div class="metric-label">' + label + '</div><div class="metric-value">' + value +
      '</div>' + (note ? '<div class="metric-note' + (tone ? ' tone-' + tone : '') + '">' + note + '</div>' : '') + '</div>';
  }
  function irr(flows) {
    function npv(r) { var s = 0; for (var i = 0; i < flows.length; i++) s += flows[i] / Math.pow(1 + r, i / 52); return s; }
    var lo = -0.99, hi = 10, flo = npv(lo), fhi = npv(hi);
    if (flo * fhi > 0) return NaN;
    for (var k = 0; k < 200; k++) {
      var mid = (lo + hi) / 2, fm = npv(mid);
      if (Math.abs(fm) < 1e-7) return mid;
      if (flo * fm < 0) { hi = mid; fhi = fm; } else { lo = mid; flo = fm; }
    }
    return (lo + hi) / 2;
  }
  function lineChart(el, P, dates, lines, fmtKind, log, yLabel) {
    var top = legendHeight(lines.map(function (l) { return l.name; }), el.clientWidth || 600) + 4;
    var inst = echarts.getInstanceByDom(el);
    if (inst) inst.dispose();
    inst = echarts.init(el);
    inst.setOption({
      animation: !reduceMotion, textStyle: { fontFamily: P.font },
      legend: { top: 0, left: 6, icon: 'roundRect', itemWidth: 14, itemHeight: 4, textStyle: baseText(P) },
      grid: { left: 8 + AX, right: 20, top: top, bottom: 8 + AX, containLabel: true },
      graphic: axisTitles(P, 'Date', [{ text: yLabel, mid: top + ((el.clientHeight || 340) - top - 28 - AX) / 2 }]),
      tooltip: Object.assign(tooltipBase(P), { trigger: 'axis', formatter: function (ps) {
        var out = '<div style="margin-bottom:4px;color:' + P.muted + '">' + fmtDate(ps[0].axisValue) + '</div>';
        ps.forEach(function (q) { out += row(q.color, q.seriesName, fmt(fmtKind, q.value[1])); });
        return out;
      } }),
      xAxis: { type: 'time', axisLine: { lineStyle: { color: P.rule } }, axisLabel: { color: P.muted, hideOverlap: true }, splitLine: { show: false } },
      yAxis: { type: log ? 'log' : 'value', scale: !log, axisLabel: { color: P.muted, formatter: function (v) { return fmt(fmtKind, v, true); } }, splitLine: { lineStyle: { color: P.grid } } },
      series: lines.map(function (l) {
        return { type: 'line', name: l.name, showSymbol: false, data: dates.map(function (d, i) { return [d, l.values[i]]; }),
          lineStyle: { width: l.width || 2, color: col(l.color, P), type: l.dash ? 'dashed' : 'solid' }, itemStyle: { color: col(l.color, P) } };
      })
    }, true);
    return inst;
  }

  // Asset explorer (TradingView Lightweight Charts)
  function initAssetExplorer() {
    var host = document.getElementById('asset-explorer');
    if (!host || typeof LightweightCharts === 'undefined') return;
    var sel = host.querySelector('select[name="asset"]');
    var chartEl = host.querySelector('.lw-chart');
    var side = host.querySelector('.explorer-side');
    var evBody = host.querySelector('.explorer-events tbody');
    var toggles = host.querySelectorAll('input[data-ma]');
    var chart = null, cache = {};

    function draw() {
      var t = sel.value;
      var go = function (d) {
        var P = palette();
        if (chart) chart.remove();
        chart = LightweightCharts.createChart(chartEl, {
          autoSize: true,
          layout: { background: { type: 'solid', color: P.surface }, textColor: P.muted, fontFamily: P.font, fontSize: 12 },
          grid: { vertLines: { color: P.grid }, horzLines: { color: P.grid } },
          rightPriceScale: { borderColor: P.rule, mode: LightweightCharts.PriceScaleMode.Logarithmic },
          timeScale: { borderColor: P.rule },
          crosshair: { mode: LightweightCharts.CrosshairMode.Normal }
        });
        var w = d.weekly;
        var candles = chart.addCandlestickSeries({ upColor: P.expand, downColor: P.contract, wickUpColor: P.expand, wickDownColor: P.contract, borderVisible: false,
          priceFormat: { type: 'price', precision: w.c[w.c.length - 1] < 10 ? 2 : 0, minMove: w.c[w.c.length - 1] < 10 ? 0.01 : 1 } });
        candles.setData(w.t.map(function (tt, i) { return { time: tt, open: w.o[i], high: w.h[i], low: w.l[i], close: w.c[i] }; }));
        var maColors = { '50': P.s1, '100': P.s7, '200': P.s2 };
        Array.prototype.forEach.call(toggles, function (tg) {
          var n = tg.getAttribute('data-ma');
          if (!tg.checked || !d.sma[n]) return;
          var ls = chart.addLineSeries({ color: maColors[n], lineWidth: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, title: n + 'W' });
          ls.setData(w.t.map(function (tt, i) { return d.sma[n][i] === null ? null : { time: tt, value: d.sma[n][i] }; }).filter(Boolean));
        });
        d.levels.forEach(function (lv) {
          candles.createPriceLine({ price: lv.price, color: lv.distance < 0 ? P.expand : P.faint, lineWidth: 1,
            lineStyle: LightweightCharts.LineStyle.Dashed, axisLabelVisible: true, title: lv.level });
        });
        candles.setMarkers(d.events.map(function (e) {
          return { time: e.week, position: 'belowBar', color: maColors[e.ma] || P.muted, shape: 'arrowUp', text: e.ma + 'W' };
        }).sort(function (a, b) { return a.time < b.time ? -1 : 1; }));
        chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, w.t.length - 260), to: w.t.length + 2 });
        var s = d.stats;
        side.innerHTML = stat('Last weekly close', fmt('price', s.last), fmtDate(s.last_date)) +
          stat('vs 50-week average', fmt('pctS', s.vs50), s.vs50 >= 0 ? 'Above' : 'Below', s.vs50 >= 0 ? 'up' : 'down') +
          stat('vs 200-week average', fmt('pctS', s.vs200), s.vs200 >= 0 ? 'Above' : 'Below', s.vs200 >= 0 ? 'up' : 'down') +
          stat('From all-time high', fmt('pctS', s.from_high), fmt('price', s.high));
        evBody.innerHTML = d.events.slice().reverse().slice(0, 8).map(function (e) {
          var c = function (v) { return '<td data-v="' + (v === null ? '' : v) + '" class="num">' + fmt('pctS', v) + '</td>'; };
          return '<tr><td>' + fmtDate(e.week) + '</td><td>' + e.ma + 'W</td>' + c(e.f13) + c(e.f26) + c(e.f52) + '</tr>';
        }).join('') || '<tr><td colspan="5">No retests of the 50, 100, or 200-week average met the study\'s rules.</td></tr>';
      };
      if (cache[t]) go(cache[t]);
      else getJSON('data/assets/' + encodeURIComponent(t) + '.json').then(function (d) { cache[t] = d; go(d); })
        .catch(function () { chartEl.innerHTML = '<p class="muted pad">Data for this asset is unavailable in this build.</p>'; });
    }
    sel.addEventListener('change', draw);
    Array.prototype.forEach.call(toggles, function (tg) { tg.addEventListener('change', draw); });
    toolRenderers.push(draw);
    draw();
  }

  // Dollar-cost averaging calculator
  function initDca() {
    var host = document.getElementById('dca-tool');
    if (!host) return;
    var f = host.querySelector('form');
    var out = host.querySelector('.dca-out');
    var chartEl = host.querySelector('.dca-chart');
    var thr = f.querySelector('input[name="threshold"]');
    var thrOut = f.querySelector('output[name="threshold-out"]');
    var amtErr = host.querySelector('.field-error');
    var cache = {};

    function run() {
      var amount = parseFloat(f.amount.value);
      if (!(amount > 0)) { amtErr.hidden = false; return; }
      amtErr.hidden = true;
      thrOut.textContent = thr.value;
      var t = f.asset.value;
      var go = function (d) {
        var w = d.weekly, sig = d.signal || [];
        var first = 0;
        while (sig.length && first < sig.length - 1 && (sig[first] === null || sig[first] === undefined)) first++;
        var firstYear = parseInt(w.t[first].slice(0, 4), 10);
        Array.prototype.forEach.call(f.start.options, function (o) { o.hidden = o.disabled = parseInt(o.value, 10) < firstYear; });
        if (parseInt(f.start.value, 10) < firstYear) f.start.value = String(firstYear);
        var startYear = parseInt(f.start.value, 10);
        var level = f.rule.value === 'custom' ? parseFloat(thr.value) : (f.rule.value === 'every' ? null : parseFloat(f.rule.value));
        var rfw = d.rf || [];
        var dates = [], base = [], rule = [], contributed = [];
        var uB = 0, uR = 0, cash = 0, weeks = 0, bought = 0;
        for (var i = 0; i < w.t.length; i++) {
          if (parseInt(w.t[i].slice(0, 4), 10) < startYear) continue;
          if (sig.length && (sig[i] === null || sig[i] === undefined) && level !== null) continue;
          var px = w.c[i];
          weeks++;
          uB += amount / px;
          cash = cash * (1 + (rfw[i] || 0)) + amount;
          if (level === null || sig[i] < level) { uR += cash / px; cash = 0; bought++; }
          dates.push(w.t[i]); base.push(uB * px); rule.push(uR * px + cash); contributed.push(weeks * amount);
        }
        if (!weeks) { out.innerHTML = '<p class="muted">No weeks in range.</p>'; return; }
        var flowsB = [], flowsR = [];
        for (var k = 0; k < weeks; k++) { flowsB.push(-amount); flowsR.push(-amount); }
        flowsB[weeks - 1] += base[weeks - 1];
        flowsR[weeks - 1] += rule[weeks - 1];
        var total = weeks * amount, endB = base[weeks - 1], endR = rule[weeks - 1];
        var ruleName = level === null ? 'Every week' : 'Buy when index < ' + level;
        out.innerHTML =
          stat('Contributed', fmt('usd', total), weeks + ' weeks from ' + fmtDate(dates[0])) +
          stat(ruleName, fmt('usd', endR), fmt('pctS', irr(flowsR)) + ' a year; bought ' + bought + ' weeks', endR >= endB ? 'up' : 'down') +
          stat('Every week', fmt('usd', endB), fmt('pctS', irr(flowsB)) + ' a year') +
          stat('Difference', fmt('pctS', endR / endB - 1), endR >= endB ? 'Rule ahead of steady buying' : 'Rule behind steady buying', endR >= endB ? 'up' : 'down');
        var P = palette();
        lineChart(chartEl, P, dates, [
          { name: ruleName, values: rule, color: 's2' },
          { name: 'Every week', values: base, color: 's1' },
          { name: 'Contributed', values: contributed, color: 'muted', dash: true, width: 1.5 }
        ], 'usd', true, 'Account value');
      };
      if (cache[t]) { go(cache[t]); return; }
      getJSON('data/assets/' + encodeURIComponent(t) + '.json').then(function (d) { cache[t] = d; go(d); })
        .catch(function () { out.innerHTML = '<p class="muted">Data is unavailable in this build.</p>'; });
    }
    f.addEventListener('input', function (e) { if (e.target === f.amount) amtErr.hidden = true; });
    f.addEventListener('change', run);
    thr.addEventListener('input', function () { thrOut.textContent = thr.value; });
    f.addEventListener('submit', function (e) { e.preventDefault(); run(); });
    f.rule.addEventListener('change', function () { host.querySelector('.thr-field').hidden = f.rule.value !== 'custom'; });
    toolRenderers.push(run);
    run();
  }

  // Portfolio builder
  function initPortfolio() {
    var host = document.getElementById('portfolio-tool');
    if (!host) return;
    var f = host.querySelector('form');
    var out = host.querySelector('.pf-out');
    var chartEl = host.querySelector('.pf-chart');
    var data = null;
    function sim(btc, stockShare, reb, start) {
      var w = { stocks: (1 - btc) * stockShare, bonds: (1 - btc) * (1 - stockShare), bitcoin: btc };
      var keys = ['stocks', 'bonds', 'bitcoin'];
      var h = keys.map(function (k) { return w[k]; });
      var val = [], rets = [], rfs = [], dates = [], i0 = -1;
      for (var i = 0; i < data.t.length; i++) {
        if (data.t[i] < start) continue;
        if (i0 < 0) i0 = i;
        var before = h[0] + h[1] + h[2];
        for (var j = 0; j < 3; j++) h[j] *= 1 + data[keys[j]][i];
        var after = h[0] + h[1] + h[2];
        rets.push(after / before - 1); rfs.push(data.rf[i]); dates.push(data.t[i]); val.push(10000 * after);
        if (reb && (i - i0 + 1) % reb === 0) h = keys.map(function (k) { return w[k] * after; });
      }
      var n = rets.length, mean = 0, ex = 0, exs = [];
      for (var k = 0; k < n; k++) { mean += rets[k]; exs.push(rets[k] - rfs[k]); ex += rets[k] - rfs[k]; }
      mean /= n; ex /= n;
      var v = 0, ve = 0;
      for (k = 0; k < n; k++) { v += Math.pow(rets[k] - mean, 2); ve += Math.pow(exs[k] - ex, 2); }
      var vol = Math.sqrt(v / (n - 1)) * Math.sqrt(52), sharpe = ex / Math.sqrt(ve / (n - 1)) * Math.sqrt(52);
      var peak = 0, mdd = 0;
      val.forEach(function (x) { peak = Math.max(peak, x); mdd = Math.min(mdd, x / peak - 1); });
      var cagr = Math.pow(val[n - 1] / 10000, 52 / n) - 1;
      return { dates: dates, val: val, cagr: cagr, vol: vol, sharpe: sharpe, mdd: mdd };
    }
    function run() {
      if (!data) return;
      var btc = parseFloat(f.btc.value) / 100, stock = parseFloat(f.stocks.value) / 100;
      f.querySelector('output[name="btc-out"]').textContent = f.btc.value + '%';
      f.querySelector('output[name="stocks-out"]').textContent = f.stocks.value + '% / ' + (100 - f.stocks.value) + '%';
      var reb = parseInt(f.rebalance.value, 10), start = f.start.value + '-01-01';
      var a = sim(btc, stock, reb, start), b = sim(0, stock, reb, start);
      var up = function (x, y) { return x >= y ? 'up' : 'down'; };
      out.innerHTML =
        stat('Annual return', fmt('pct', a.cagr), 'vs ' + fmt('pct', b.cagr) + ' without Bitcoin', up(a.cagr, b.cagr)) +
        stat('Volatility', fmt('pct', a.vol), 'vs ' + fmt('pct', b.vol), a.vol <= b.vol ? 'up' : 'down') +
        stat('Sharpe ratio', a.sharpe.toFixed(2), 'vs ' + b.sharpe.toFixed(2), up(a.sharpe, b.sharpe)) +
        stat('Max drawdown', fmt('pct', a.mdd), 'vs ' + fmt('pct', b.mdd), a.mdd >= b.mdd ? 'up' : 'down');
      var label = (f.btc.value) + '% Bitcoin';
      lineChart(chartEl, palette(), a.dates, [
        { name: label, values: a.val, color: 's2' },
        { name: 'No Bitcoin', values: b.val, color: 's1' }
      ], 'usd', true, 'Value of $10,000');
    }
    getJSON('data/portfolio.json').then(function (d) {
      data = d;
      var years = {};
      d.t.forEach(function (t) { years[t.slice(0, 4)] = 1; });
      f.start.innerHTML = Object.keys(years).slice(0, -1).map(function (y, i) { return '<option' + (i === 0 ? ' selected' : '') + '>' + y + '</option>'; }).join('');
      run();
    }).catch(function () { out.innerHTML = '<p class="muted">Data is unavailable in this build.</p>'; });
    f.addEventListener('input', run);
    toolRenderers.push(run);
  }

  // ---------------------------------------------------------------------------
  // Boot
  // ---------------------------------------------------------------------------
  // ---- Definitions: a term opens a small card with what it means and why it matters here
  function initTerms() {
    var src = document.getElementById('terms'), defs = src ? JSON.parse(src.textContent) : null, pop = null, from = null;
    if (!defs) return;
    function close(back) {
      if (!pop) return;
      pop.remove(); pop = null;
      from.setAttribute('aria-expanded', 'false');
      if (back) from.focus();
      from = null;
    }
    function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }
    function open(a) {
      var d = defs[a.getAttribute('data-term')];
      close(false);
      from = a;
      pop = el('div', 'def');
      pop.setAttribute('role', 'dialog');
      pop.setAttribute('aria-label', d[0]);
      pop.tabIndex = -1;
      var x = el('button', 'def-x', '\u00d7');
      x.type = 'button';
      x.setAttribute('aria-label', 'Close');
      x.addEventListener('click', function () { close(true); });
      var all = el('a', 'def-all', 'All terms');
      all.href = a.href.split('#')[0];
      [x, el('p', 'def-t', d[0]), el('p', '', d[1]), el('p', 'def-h', 'Why it matters here'), el('p', '', d[2]), all].forEach(function (n) { pop.appendChild(n); });
      document.body.appendChild(pop);
      var r = a.getClientRects()[0], w = document.documentElement.clientWidth, gap = 8;
      var left = Math.max(16, Math.min(r.left, w - pop.offsetWidth - 16));
      var below = r.bottom + gap, above = r.top - gap - pop.offsetHeight;
      pop.style.left = (left + window.scrollX) + 'px';
      pop.style.top = ((below + pop.offsetHeight > window.innerHeight && above > 60 ? above : below) + window.scrollY) + 'px';
      a.setAttribute('aria-expanded', 'true');
      pop.focus({ preventScroll: true });
    }
    document.addEventListener('click', function (e) {
      var a = e.target.closest ? e.target.closest('a.term') : null;
      if (a && defs[a.getAttribute('data-term')] && !e.metaKey && !e.ctrlKey && !e.shiftKey) {
        e.preventDefault();
        if (a === from) close(false); else open(a);
      } else if (pop && !pop.contains(e.target)) close(false);
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && pop) close(true); });
    window.addEventListener('resize', function () { close(false); });
  }

  function boot() {
    var btn = document.querySelector('.theme-toggle');
    if (btn) btn.addEventListener('click', function () { setTheme(currentTheme() === 'dark' ? 'light' : 'dark'); });
    initTabs();
    initFilters();
    initTables();
    initCollapsible();
    initTerms();
    renderVisible();
    initAssetExplorer();
    initDca();
    initPortfolio();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
