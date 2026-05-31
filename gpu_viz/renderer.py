"""
gpu_viz/renderer.py — Generate standalone interactive HTML report.

All CSS, JavaScript, and data are embedded inline.
No CDN dependencies — works fully offline.
"""

import json
from gpu_viz.parser import NcuReport
from gpu_viz.metrics import analyze_kernel


def render(report: NcuReport) -> str:
    """Render NcuReport to a standalone HTML string."""
    kernels_json = _build_report_json(report)
    return _HTML_TEMPLATE.replace("/*__REPORT_DATA__*/", kernels_json)


def _build_report_json(report: NcuReport) -> str:
    kernel_dicts = []
    for k in report.kernels:
        analysis = analyze_kernel(k)
        kd = {
            "name": k.name,
            "id": k.id,
            "duration_ns": k.duration_ns,
            "grid": list(k.grid),
            "block": list(k.block),
            "metrics": k.metrics,
            "analysis": {
                "occupancy": {
                    "achieved_pct": analysis.occupancy.achieved_pct,
                    "theoretical_pct": analysis.occupancy.theoretical_pct,
                    "registers_per_thread": analysis.occupancy.registers_per_thread,
                    "shared_mem_bytes": analysis.occupancy.shared_mem_bytes,
                    "block_size": analysis.occupancy.block_size,
                    "limiter": analysis.occupancy.limiter,
                },
                "bottleneck": {
                    "classification": analysis.bottleneck.classification,
                    "sm_throughput_pct": analysis.bottleneck.sm_throughput_pct,
                    "memory_throughput_pct": analysis.bottleneck.memory_throughput_pct,
                    "l1_throughput_pct": analysis.bottleneck.l1_throughput_pct,
                    "l2_throughput_pct": analysis.bottleneck.l2_throughput_pct,
                    "dram_throughput_pct": analysis.bottleneck.dram_throughput_pct,
                    "fp32_throughput_pct": analysis.bottleneck.fp32_throughput_pct,
                },
                "stalls": [
                    {"name": s.name, "pct": s.pct} for s in analysis.stalls
                ],
                "memory": {
                    "l1_hit_rate": analysis.memory.l1_hit_rate,
                    "l2_hit_rate": analysis.memory.l2_hit_rate,
                    "l1_throughput_pct": analysis.memory.l1_throughput_pct,
                    "l2_throughput_pct": analysis.memory.l2_throughput_pct,
                    "dram_throughput_pct": analysis.memory.dram_throughput_pct,
                    "global_load_efficiency": analysis.memory.global_load_efficiency,
                    "global_store_efficiency": analysis.memory.global_store_efficiency,
                },
            },
            "source_lines": [
                {
                    "file": sl.file,
                    "line": sl.line,
                    "code": sl.code,
                    "cycles": sl.cycles,
                    "pct": sl.pct,
                    "assembly": [
                        {
                            "offset": a.offset,
                            "opcode": a.opcode,
                            "operands": a.operands,
                            "cycles": a.cycles,
                            "pct": a.pct,
                        }
                        for a in sl.assembly
                    ],
                }
                for sl in k.source_lines
            ],
        }
        kernel_dicts.append(kd)

    data = {
        "source_file": report.source_file,
        "generated_at": report.generated_at,
        "kernels": kernel_dicts,
    }
    return json.dumps(data, ensure_ascii=False)


# ---------------------------------------------------------------------------
# HTML Template — all CSS and JS inline
# ---------------------------------------------------------------------------

_HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GPU Viz — Kernel Profiler Report</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Consolas','Menlo',monospace;background:#0d1117;color:#e6edf3;min-height:100vh}
a{color:#58a6ff}
header{background:#161b22;border-bottom:1px solid #30363d;padding:16px 24px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
header h1{font-size:1.3rem;color:#58a6ff;letter-spacing:.05em}
header .badge{background:#21262d;border:1px solid #30363d;border-radius:6px;padding:4px 10px;font-size:.8rem;color:#8b949e}
header .badge span{color:#e6edf3}
#kernel-select{background:#21262d;border:1px solid #30363d;color:#e6edf3;border-radius:6px;padding:6px 10px;font-size:.85rem;cursor:pointer}
nav{background:#161b22;border-bottom:1px solid #30363d;display:flex;gap:0}
nav button{background:none;border:none;border-bottom:2px solid transparent;color:#8b949e;cursor:pointer;font-size:.85rem;padding:10px 20px;transition:all .15s;font-family:inherit}
nav button:hover{color:#e6edf3;background:#21262d}
nav button.active{color:#58a6ff;border-bottom-color:#58a6ff}
.tab-content{display:none;padding:20px 24px}
.tab-content.active{display:block}
/* Metric cards */
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:20px}
.card{background:#161b22;border:1px solid #30363d;border-radius:8px;padding:16px}
.card .label{color:#8b949e;font-size:.75rem;text-transform:uppercase;letter-spacing:.08em;margin-bottom:8px}
.card .value{font-size:1.6rem;font-weight:700;color:#e6edf3}
.card .sub{font-size:.8rem;color:#8b949e;margin-top:4px}
.card.compute .value{color:#f0883e}
.card.memory .value{color:#79c0ff}
.card.good .value{color:#56d364}
.card.warn .value{color:#ffd600}
.card.bad .value{color:#f85149}
/* Section headings */
h2{font-size:1rem;color:#8b949e;text-transform:uppercase;letter-spacing:.1em;margin:20px 0 12px;border-bottom:1px solid #21262d;padding-bottom:8px}
/* Bar chart */
.bar-group{margin-bottom:12px}
.bar-label{display:flex;justify-content:space-between;font-size:.82rem;color:#8b949e;margin-bottom:4px}
.bar-track{background:#21262d;border-radius:4px;height:16px;overflow:hidden}
.bar-fill{height:100%;border-radius:4px;transition:width .3s}
.bar-fill.compute{background:linear-gradient(90deg,#f0883e,#ffa14a)}
.bar-fill.memory{background:linear-gradient(90deg,#388bfd,#79c0ff)}
.bar-fill.l1{background:#56d364}
.bar-fill.l2{background:#79c0ff}
.bar-fill.dram{background:#f85149}
.bar-fill.stall{background:#ffd600}
.bar-fill.generic{background:#8b949e}
/* Occupancy gauge */
.occ-grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}
.gauge-wrap{display:flex;flex-direction:column;align-items:center}
.gauge-label{font-size:.8rem;color:#8b949e;margin-top:8px}
/* Stall list */
.stall-list{display:flex;flex-direction:column;gap:8px}
/* Code hotspots */
.hotspot-layout{display:grid;grid-template-columns:1fr 420px;gap:16px;align-items:start}
.hotspot-layout.no-asm{grid-template-columns:1fr}
#source-container{background:#0d1117;border:1px solid #30363d;border-radius:8px;overflow:auto;max-height:70vh;font-size:.82rem}
.src-line{display:flex;align-items:center;gap:8px;padding:3px 12px;cursor:pointer;transition:background .1s;border-bottom:1px solid #161b22}
.src-line:hover{background:#21262d}
.src-line.selected{background:#1c2128;border-left:3px solid #58a6ff}
.src-lineno{color:#484f58;width:40px;text-align:right;flex-shrink:0;font-size:.75rem}
.src-heat{height:14px;border-radius:2px;width:0;transition:width .3s;flex-shrink:0}
.src-pct{width:46px;text-align:right;color:#8b949e;font-size:.75rem;flex-shrink:0}
.src-code{color:#c9d1d9;white-space:pre;flex:1}
.src-line.hot .src-code{color:#ffa14a}
.src-line.very-hot .src-code{color:#f85149}
/* Assembly panel */
#asm-panel{background:#161b22;border:1px solid #30363d;border-radius:8px;overflow:hidden;display:none}
#asm-panel.visible{display:block}
.asm-header{background:#21262d;padding:10px 14px;border-bottom:1px solid #30363d}
.asm-source-label{font-size:.8rem;color:#8b949e}
.asm-source-code{font-size:.85rem;color:#c9d1d9;margin-top:4px;white-space:pre-wrap;word-break:break-all}
.asm-lines{overflow:auto;max-height:60vh;padding:8px 0}
.asm-instr{display:flex;align-items:center;gap:8px;padding:4px 14px;font-size:.8rem;border-left:3px solid transparent;transition:background .1s}
.asm-instr:hover{background:#21262d}
.asm-offset{color:#484f58;width:60px;flex-shrink:0}
.asm-opcode{color:#79c0ff;width:100px;flex-shrink:0;font-weight:600}
.asm-operands{color:#c9d1d9;flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.asm-pct{width:44px;text-align:right;color:#8b949e;flex-shrink:0}
.asm-bar{height:12px;border-radius:2px;flex-shrink:0}
.empty-msg{padding:40px;text-align:center;color:#484f58;font-size:.9rem}
/* Bottleneck badge */
.bottleneck-badge{display:inline-block;padding:4px 12px;border-radius:20px;font-size:.85rem;font-weight:600;margin-bottom:16px}
.bottleneck-badge.compute{background:#2d1b00;color:#f0883e;border:1px solid #f0883e}
.bottleneck-badge.memory{background:#001d3d;color:#79c0ff;border:1px solid #388bfd}
.bottleneck-badge.unknown{background:#21262d;color:#8b949e;border:1px solid #30363d}
/* SVG gauge */
.gauge-svg{display:block}
/* Scrollbar */
::-webkit-scrollbar{width:6px;height:6px}
::-webkit-scrollbar-track{background:#0d1117}
::-webkit-scrollbar-thumb{background:#30363d;border-radius:3px}
</style>
</head>
<body>

<header>
  <h1>&#x1F4CA; GPU Viz</h1>
  <select id="kernel-select" onchange="selectKernel(this.value)"></select>
  <span class="badge">Duration: <span id="hdr-duration">—</span></span>
  <span class="badge">Grid: <span id="hdr-grid">—</span></span>
  <span class="badge">Block: <span id="hdr-block">—</span></span>
  <span class="badge" style="margin-left:auto;font-size:.75rem;color:#484f58" id="hdr-src"></span>
</header>

<nav>
  <button class="active" onclick="switchTab('overview',this)">Overview</button>
  <button onclick="switchTab('occupancy',this)">Occupancy</button>
  <button onclick="switchTab('memory',this)">Memory</button>
  <button onclick="switchTab('bottlenecks',this)">Bottlenecks</button>
  <button onclick="switchTab('hotspots',this)">&#x1F525; Code Hotspots</button>
</nav>

<div id="tab-overview" class="tab-content active"></div>
<div id="tab-occupancy" class="tab-content"></div>
<div id="tab-memory" class="tab-content"></div>
<div id="tab-bottlenecks" class="tab-content"></div>
<div id="tab-hotspots" class="tab-content"></div>

<script>
const REPORT_DATA = /*__REPORT_DATA__*/;

let currentKernel = null;

// ---------------------------------------------------------------------------
// Init
// ---------------------------------------------------------------------------
(function init() {
  document.getElementById('hdr-src').textContent = REPORT_DATA.source_file || '';
  const sel = document.getElementById('kernel-select');
  REPORT_DATA.kernels.forEach((k, i) => {
    const opt = document.createElement('option');
    opt.value = k.name;
    opt.textContent = k.name.length > 60 ? k.name.slice(0,57)+'...' : k.name;
    sel.appendChild(opt);
  });
  if (REPORT_DATA.kernels.length > 0) selectKernel(REPORT_DATA.kernels[0].name);
})();

function selectKernel(name) {
  currentKernel = REPORT_DATA.kernels.find(k => k.name === name);
  if (!currentKernel) return;
  document.getElementById('hdr-duration').textContent =
    currentKernel.duration_ns ? fmtDuration(currentKernel.duration_ns) : '—';
  document.getElementById('hdr-grid').textContent =
    currentKernel.grid ? currentKernel.grid.join('×') : '—';
  document.getElementById('hdr-block').textContent =
    currentKernel.block ? currentKernel.block.join('×') : '—';
  renderOverview(currentKernel);
  renderOccupancy(currentKernel);
  renderMemory(currentKernel);
  renderBottlenecks(currentKernel);
  renderHotspots(currentKernel);
}

function switchTab(name, btn) {
  document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));
  document.getElementById('tab-' + name).classList.add('active');
  if (btn) btn.classList.add('active');
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
function esc(s) {
  return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}
function fmtDuration(ns) {
  if (ns >= 1e9) return (ns/1e9).toFixed(2) + ' s';
  if (ns >= 1e6) return (ns/1e6).toFixed(2) + ' ms';
  if (ns >= 1e3) return (ns/1e3).toFixed(2) + ' μs';
  return ns.toFixed(0) + ' ns';
}
function fmtPct(v) { return v > 0 ? v.toFixed(1) + '%' : '—'; }

function heatColor(pct) {
  // 0→green, 50→yellow, 100→red
  pct = Math.max(0, Math.min(100, pct));
  if (pct < 50) {
    const t = pct / 50;
    return lerpColor('#00c853','#ffd600',t);
  } else {
    const t = (pct-50)/50;
    return lerpColor('#ffd600','#f85149',t);
  }
}
function lerpColor(a, b, t) {
  const ah = parseInt(a.slice(1),16), bh = parseInt(b.slice(1),16);
  const ar = (ah>>16)&0xff, ag = (ah>>8)&0xff, ab = ah&0xff;
  const br = (bh>>16)&0xff, bg = (bh>>8)&0xff, bb = bh&0xff;
  const r = Math.round(ar + (br-ar)*t);
  const g = Math.round(ag + (bg-ag)*t);
  const blue = Math.round(ab + (bb-ab)*t);
  return '#'+[r,g,blue].map(v=>v.toString(16).padStart(2,'0')).join('');
}

function barHtml(label, pct, cls) {
  return '<div class="bar-group">'
    + '<div class="bar-label"><span>'+esc(label)+'</span><span>'+fmtPct(pct)+'</span></div>'
    + '<div class="bar-track"><div class="bar-fill '+cls+'" style="width:'+Math.min(100,pct||0)+'%"></div></div>'
    + '</div>';
}

function svgGauge(pct, label, color) {
  const r = 70, cx = 90, cy = 90;
  const angle = pct/100 * 270 - 135; // -135° to +135°
  const rad = angle * Math.PI/180;
  const ex = cx + r*Math.cos(rad);
  const ey = cy + r*Math.sin(rad);
  const la = 270 * Math.PI/180;
  const startX = cx + r*Math.cos(-135*Math.PI/180);
  const startY = cy + r*Math.sin(-135*Math.PI/180);
  const endX = cx + r*Math.cos(135*Math.PI/180);
  const endY = cy + r*Math.sin(135*Math.PI/180);
  const lf = pct >= 50 ? 1 : 0;
  return '<svg class="gauge-svg" width="180" height="130" viewBox="0 0 180 130">'
    + '<path d="M'+startX+','+startY+' A'+r+','+r+' 0 1,1 '+endX+','+endY+'" fill="none" stroke="#21262d" stroke-width="14" stroke-linecap="round"/>'
    + (pct > 0 ? '<path d="M'+startX+','+startY+' A'+r+','+r+' 0 '+lf+',1 '+ex+','+ey+'" fill="none" stroke="'+color+'" stroke-width="14" stroke-linecap="round"/>' : '')
    + '<text x="90" y="88" text-anchor="middle" fill="#e6edf3" font-size="22" font-family="Consolas,monospace" font-weight="700">'+(pct||0).toFixed(1)+'%</text>'
    + '<text x="90" y="110" text-anchor="middle" fill="#8b949e" font-size="11" font-family="Consolas,monospace">'+esc(label)+'</text>'
    + '</svg>';
}

// ---------------------------------------------------------------------------
// Overview Tab
// ---------------------------------------------------------------------------
function renderOverview(k) {
  const a = k.analysis;
  const bc = a.bottleneck.classification;
  document.getElementById('tab-overview').innerHTML =
    '<h2>Kernel Overview</h2>'
    + '<div class="cards">'
    + metricCard('Duration', k.duration_ns ? fmtDuration(k.duration_ns) : '—', '', '')
    + metricCard('SM Throughput', fmtPct(a.bottleneck.sm_throughput_pct), 'of peak', bc==='compute'?'compute':'')
    + metricCard('Memory Throughput', fmtPct(a.bottleneck.memory_throughput_pct), 'of peak', bc==='memory'?'memory':'')
    + metricCard('Achieved Occupancy', fmtPct(a.occupancy.achieved_pct), '', a.occupancy.achieved_pct>70?'good':a.occupancy.achieved_pct>40?'warn':'bad')
    + metricCard('L2 Hit Rate', fmtPct(a.memory.l2_hit_rate), '', a.memory.l2_hit_rate>80?'good':a.memory.l2_hit_rate>50?'warn':'bad')
    + metricCard('DRAM Bandwidth', fmtPct(a.memory.dram_throughput_pct), 'of peak', '')
    + '</div>'
    + '<div class="bottleneck-badge '+bc+'">&#9888; '+bc.toUpperCase()+' BOUND</div>'
    + (a.stalls.length ? '<h2>Top Stall Reasons</h2>' + stallBars(a.stalls.slice(0,5)) : '');
}

function metricCard(label, value, sub, cls) {
  return '<div class="card '+cls+'">'
    + '<div class="label">'+esc(label)+'</div>'
    + '<div class="value">'+esc(value)+'</div>'
    + (sub ? '<div class="sub">'+esc(sub)+'</div>' : '')
    + '</div>';
}

function stallBars(stalls) {
  return '<div class="stall-list">'+stalls.map(s=>barHtml(s.name,s.pct,'stall')).join('')+'</div>';
}

// ---------------------------------------------------------------------------
// Occupancy Tab
// ---------------------------------------------------------------------------
function renderOccupancy(k) {
  const o = k.analysis.occupancy;
  document.getElementById('tab-occupancy').innerHTML =
    '<h2>Occupancy</h2>'
    + '<div class="occ-grid">'
    + '<div>'
    + '<div class="cards">'
    + metricCard('Achieved Occupancy', fmtPct(o.achieved_pct), '', o.achieved_pct>70?'good':o.achieved_pct>40?'warn':'bad')
    + metricCard('Theoretical Max', o.theoretical_pct>0?o.theoretical_pct+' warps/sched':'—','','')
    + metricCard('Registers / Thread', o.registers_per_thread||'—', '', o.registers_per_thread>=64?'bad':o.registers_per_thread>=32?'warn':'good')
    + metricCard('Shared Memory', o.shared_mem_bytes>0?(o.shared_mem_bytes/1024).toFixed(1)+' KB':'—','','')
    + '</div>'
    + '<h2>Occupancy Limiters</h2>'
    + barHtml('Register Pressure', Math.min(100, (o.registers_per_thread||0)/64*100), 'compute')
    + barHtml('Shared Memory', Math.min(100, (o.shared_mem_bytes||0)/49152*100), 'memory')
    + barHtml('Block Size Factor', o.block_size>0?Math.min(100,(1-Math.abs(o.block_size-256)/256)*100):0, 'generic')
    + '<p style="margin-top:12px;font-size:.8rem;color:#8b949e">Primary limiter: <strong style="color:#e6edf3">'+o.limiter+'</strong></p>'
    + '</div>'
    + '<div class="gauge-wrap">'
    + svgGauge(o.achieved_pct, 'Achieved Occupancy', '#56d364')
    + (o.theoretical_pct>0 ? svgGauge(Math.min(100,o.achieved_pct/o.theoretical_pct*100),'vs Theoretical','#79c0ff') : '')
    + '</div>'
    + '</div>';
}

// ---------------------------------------------------------------------------
// Memory Tab
// ---------------------------------------------------------------------------
function renderMemory(k) {
  const m = k.analysis.memory;
  document.getElementById('tab-memory').innerHTML =
    '<h2>Memory Subsystem</h2>'
    + '<div class="cards">'
    + metricCard('L1 Hit Rate', fmtPct(m.l1_hit_rate), '', m.l1_hit_rate>80?'good':m.l1_hit_rate>50?'warn':'bad')
    + metricCard('L2 Hit Rate', fmtPct(m.l2_hit_rate), '', m.l2_hit_rate>80?'good':m.l2_hit_rate>50?'warn':'bad')
    + metricCard('Global Load Eff.', fmtPct(m.global_load_efficiency), '', m.global_load_efficiency>80?'good':'warn')
    + metricCard('Global Store Eff.', fmtPct(m.global_store_efficiency), '', m.global_store_efficiency>80?'good':'warn')
    + '</div>'
    + '<h2>Bandwidth Utilization</h2>'
    + barHtml('L1 Cache Throughput', m.l1_throughput_pct, 'l1')
    + barHtml('L2 Cache Throughput', m.l2_throughput_pct, 'l2')
    + barHtml('DRAM Throughput', m.dram_throughput_pct, 'dram');
}

// ---------------------------------------------------------------------------
// Bottlenecks Tab
// ---------------------------------------------------------------------------
function renderBottlenecks(k) {
  const b = k.analysis.bottleneck;
  const stalls = k.analysis.stalls;
  let html = '<h2>Bottleneck Analysis</h2>'
    + '<div class="bottleneck-badge '+b.classification+'">'+b.classification.toUpperCase()+' BOUND</div>'
    + '<h2>Throughput Utilization</h2>'
    + barHtml('SM (Compute) Throughput', b.sm_throughput_pct, 'compute')
    + barHtml('Memory Throughput', b.memory_throughput_pct, 'memory')
    + barHtml('FP32 Throughput', b.fp32_throughput_pct, 'compute')
    + barHtml('L1 Cache Throughput', b.l1_throughput_pct, 'l1')
    + barHtml('L2 Cache Throughput', b.l2_throughput_pct, 'l2')
    + barHtml('DRAM Throughput', b.dram_throughput_pct, 'dram');
  if (stalls.length) {
    html += '<h2>Stall Reasons</h2>' + stallBars(stalls);
  }
  document.getElementById('tab-bottlenecks').innerHTML = html;
}

// ---------------------------------------------------------------------------
// Code Hotspots Tab (★ Star Feature)
// ---------------------------------------------------------------------------
function renderHotspots(k) {
  const lines = k.source_lines || [];
  const container = document.getElementById('tab-hotspots');
  if (!lines.length) {
    container.innerHTML =
      '<div class="empty-msg">'
      + '&#x1F4C4; No source-level data available.<br><br>'
      + 'Rerun with <code style="background:#21262d;padding:2px 6px;border-radius:4px">--section SourceCounters</code>:<br><br>'
      + '<code style="background:#21262d;padding:6px 12px;border-radius:4px;display:inline-block">ncu --section SourceCounters --csv ./your_app &gt; source.csv</code><br><br>'
      + 'Then: <code style="background:#21262d;padding:6px 12px;border-radius:4px;display:inline-block">gv parse metrics.csv --source source.csv -o report.html</code>'
      + '</div>';
    return;
  }

  const maxPct = Math.max(...lines.map(l => l.pct)) || 1;
  const hasAsm = lines.some(l => l.assembly && l.assembly.length > 0);

  let srcHtml = '';
  lines.forEach((line, idx) => {
    const rel = line.pct / maxPct * 100;
    const color = heatColor(rel);
    const hotCls = line.pct > 15 ? 'very-hot' : line.pct > 5 ? 'hot' : '';
    srcHtml +=
      '<div class="src-line '+hotCls+'" id="srcline-'+idx+'" onclick="selectLine('+idx+')">'
      + '<span class="src-lineno">'+line.line+'</span>'
      + '<div class="src-heat" style="width:'+Math.max(2,rel*0.5)+'px;background:'+color+'"></div>'
      + '<span class="src-pct">'+(line.pct>0?line.pct.toFixed(1)+'%':'')+'</span>'
      + '<code class="src-code">'+esc(line.code||'')+'</code>'
      + '</div>';
  });

  container.innerHTML =
    '<h2>Code Hotspots <span style="color:#484f58;font-size:.75rem;font-weight:normal">click a line to inspect assembly</span></h2>'
    + '<div class="hotspot-layout' + (hasAsm?'':' no-asm') + '">'
    + '<div id="source-container">'+srcHtml+'</div>'
    + '<div id="asm-panel"><div class="empty-msg" style="padding:20px">&#x1F4AC; Click a source line<br>to see SASS assembly</div></div>'
    + '</div>';

  window._hotspotLines = lines;
  window._selectedLine = null;
}

function selectLine(idx) {
  const lines = window._hotspotLines || [];
  const line = lines[idx];
  if (!line) return;

  // Highlight selected
  document.querySelectorAll('.src-line').forEach(el => el.classList.remove('selected'));
  const el = document.getElementById('srcline-'+idx);
  if (el) el.classList.add('selected');

  window._selectedLine = idx;
  const panel = document.getElementById('asm-panel');
  if (!panel) return;

  if (!line.assembly || line.assembly.length === 0) {
    panel.innerHTML =
      '<div class="asm-header">'
      + '<div class="asm-source-label">'+esc(line.file)+':'+line.line+'</div>'
      + '<div class="asm-source-code">'+esc(line.code)+'</div>'
      + '</div>'
      + '<div class="empty-msg" style="padding:20px">No assembly data for this line.<br>Add <code>-lineinfo</code> to nvcc flags.</div>';
    panel.classList.add('visible');
    return;
  }

  const maxAsmPct = Math.max(...line.assembly.map(a => a.pct)) || 1;
  let asmHtml = line.assembly.map(a => {
    const rel = a.pct / maxAsmPct * 100;
    const color = heatColor(rel);
    const barW = Math.max(2, rel * 0.4);
    return '<div class="asm-instr" style="border-left-color:'+color+'">'
      + '<span class="asm-offset">'+esc(a.offset)+'</span>'
      + '<span class="asm-opcode">'+esc(a.opcode)+'</span>'
      + '<span class="asm-operands">'+esc(a.operands)+'</span>'
      + '<span class="asm-pct">'+(a.pct>0?a.pct.toFixed(1)+'%':'')+'</span>'
      + '<div class="asm-bar" style="width:'+barW+'px;background:'+color+'"></div>'
      + '</div>';
  }).join('');

  panel.innerHTML =
    '<div class="asm-header">'
    + '<div class="asm-source-label">&#x1F527; '+esc(line.file)+':'+line.line+'  <span style="color:#8b949e;font-size:.75rem">('+line.pct.toFixed(1)+'% of kernel cycles)</span></div>'
    + '<div class="asm-source-code">'+esc(line.code)+'</div>'
    + '</div>'
    + '<div class="asm-lines">'+asmHtml+'</div>';
  panel.classList.add('visible');
}
</script>
</body>
</html>'''
