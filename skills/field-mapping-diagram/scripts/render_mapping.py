#!/usr/bin/env python3
"""Render a local, interactive field-lineage mapping HTML."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any

RULES = {
    "copy",
    "rename",
    "transform",
    "derive",
    "merge",
    "fallback",
    "pair",
    "preserve",
    "drop",
    "synthetic",
}


def fail(message: str) -> "None":
    raise SystemExit(f"mapping manifest error: {message}")


def require_unique(items: list[dict[str, Any]], label: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for item in items:
        item_id = item.get("id")
        if not isinstance(item_id, str) or not item_id:
            fail(f"{label} requires a non-empty string id")
        if item_id in result:
            fail(f"duplicate {label} id: {item_id}")
        result[item_id] = item
    return result


def validate(model: dict[str, Any]) -> None:
    if model.get("version") != "1":
        fail("version must be \"1\"")
    if not isinstance(model.get("title"), str) or not model["title"].strip():
        fail("title is required")

    stages_raw = model.get("stages")
    fields_raw = model.get("fields")
    edges_raw = model.get("edges")
    groups_raw = model.get("groups", [])
    tables_raw = model.get("tables", [])
    if not all(isinstance(value, list) for value in (stages_raw, fields_raw, edges_raw, groups_raw, tables_raw)):
        fail("stages, fields, edges, groups and tables must be arrays")

    stages = require_unique(stages_raw, "stage")
    fields = require_unique(fields_raw, "field")
    edges = require_unique(edges_raw, "edge")
    require_unique(groups_raw, "group")
    tables = require_unique(tables_raw, "table")
    if len(stages) < 2:
        fail("at least two stages are required")

    stage_order = list(stages)
    stage_indexes = {stage_id: index for index, stage_id in enumerate(stage_order)}
    for stage_id, stage in stages.items():
        if stage.get("kind") not in {"source", "transform", "target"}:
            fail(f"stage {stage_id} has unsupported kind {stage.get('kind')!r}")
        if not isinstance(stage.get("label"), str) or not stage["label"].strip():
            fail(f"stage {stage_id} requires label")

    for table_id, table in tables.items():
        if table.get("stage") not in stages:
            fail(f"table {table_id} references unknown stage {table.get('stage')!r}")
        if not isinstance(table.get("label"), str) or not table["label"].strip():
            fail(f"table {table_id} requires label")

    for field_id, field in fields.items():
        stage_id = field.get("stage")
        if stage_id not in stages:
            fail(f"field {field_id} references unknown stage {stage_id!r}")
        for key in ("path", "type"):
            if not isinstance(field.get(key), str) or not field[key].strip():
                fail(f"field {field_id} requires {key}")
        table_id = field.get("table")
        if table_id is not None:
            if table_id not in tables:
                fail(f"field {field_id} references unknown table {table_id!r}")
            if tables[table_id]["stage"] != stage_id:
                fail(f"field {field_id} table and stage disagree")

    for edge_id, edge in edges.items():
        from_id = edge.get("from")
        to_id = edge.get("to")
        if from_id not in fields or to_id not in fields:
            fail(f"edge {edge_id} references an unknown field endpoint")
        if edge.get("rule") not in RULES:
            fail(f"edge {edge_id} has unsupported rule {edge.get('rule')!r}")
        from_stage = fields[from_id]["stage"]
        to_stage = fields[to_id]["stage"]
        if stage_indexes[to_stage] - stage_indexes[from_stage] != 1:
            fail(f"edge {edge_id} must connect adjacent stages")
        for key in ("label", "detail", "evidence"):
            if not isinstance(edge.get(key), str) or not edge[key].strip():
                fail(f"edge {edge_id} requires {key}")
        tags = edge.get("tags", [])
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            fail(f"edge {edge_id} tags must be an array of strings")


def render(model: dict[str, Any]) -> str:
    data = json.dumps(model, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    title = html.escape(model["title"])
    subtitle = html.escape(model.get("subtitle", ""))
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
:root {{
  --surface:#fff; --surface-muted:#f6f8fa; --surface-raised:#fff;
  --text:#182330; --secondary:#64748b; --tertiary:#8a97a6;
  --border:#dce3eb; --strong:#b9c4d1; --source:#0f766e;
  --transform:#4f46a5; --target:#2563a5; --warning:#a16207;
  --risk:#c2410c; --copy:#087f5b; --rename:#2563eb; --transform-rule:#7c3aed;
  --derive:#9333ea; --merge:#c2410c; --fallback:#b77900; --pair:#db2777;
  --preserve:#475569; --aggregate:#0f172a;
  --shadow:0 1px 2px rgba(15,23,42,.05);
  --radius:8px; --radius-lg:12px;
}}
html[data-theme="dark"] {{
  --surface:#111820; --surface-muted:#18212b; --surface-raised:#151e27;
  --text:#e8edf3; --secondary:#a7b3c0; --tertiary:#7f8c99;
  --border:#2d3947; --strong:#475668; --source:#2dd4bf;
  --transform:#a5a0ff; --target:#60a5fa; --warning:#fbbf24;
  --risk:#fb923c; --copy:#34d399; --rename:#60a5fa; --transform-rule:#a78bfa;
  --derive:#c084fc; --merge:#fb923c; --fallback:#facc15; --pair:#f472b6;
  --preserve:#cbd5e1; --aggregate:#e2e8f0;
  --shadow:none;
}}
* {{ box-sizing:border-box; }}
body {{
  margin:0; color:var(--text); background:var(--surface-muted);
  font:14px/1.5 Inter, ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}}
button, input, select {{ font:inherit; color:inherit; }}
button, select, input {{ border:1px solid var(--border); background:var(--surface); }}
button {{ cursor:pointer; }}
button:focus-visible, select:focus-visible, input:focus-visible, .field:focus-visible {{
  outline:3px solid color-mix(in srgb, var(--target) 35%, transparent); outline-offset:2px;
}}
.page {{ max-width:1660px; margin:0 auto; padding:28px; }}
.hero {{ display:flex; justify-content:space-between; gap:24px; align-items:flex-start; margin-bottom:18px; }}
.eyebrow {{ color:var(--transform); font-size:12px; font-weight:700; letter-spacing:.12em; text-transform:uppercase; }}
h1 {{ margin:4px 0 4px; font-size:24px; line-height:1.2; letter-spacing:-.02em; }}
.subtitle {{ margin:0; color:var(--secondary); max-width:900px; }}
.header-actions {{ display:flex; gap:8px; flex:none; }}
.button {{ border-radius:7px; padding:8px 11px; min-height:36px; }}
.button[aria-pressed="true"] {{ color:var(--transform); border-color:var(--transform); background:color-mix(in srgb, var(--transform) 8%, var(--surface)); }}
.stats {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; margin:16px 0; }}
.stat {{ border:1px solid var(--border); background:var(--surface); border-radius:var(--radius-lg); padding:12px 14px; }}
.stat strong {{ display:block; font-size:20px; line-height:1.1; }}
.stat span {{ color:var(--secondary); font-size:12px; }}
.toolbar {{
  display:grid; grid-template-columns:minmax(240px,320px) minmax(220px,1fr) auto; gap:12px;
  padding:12px; border:1px solid var(--border); background:var(--surface);
  border-radius:var(--radius-lg) var(--radius-lg) 0 0;
}}
.control {{ min-height:38px; border-radius:7px; padding:7px 10px; }}
.control-group {{ display:flex; flex-direction:column; gap:4px; min-width:0; }}
.control-label {{ color:var(--secondary); font-size:11px; font-weight:650; }}
.control-help {{ color:var(--tertiary); font-size:11px; line-height:1.35; }}
.legend {{ display:flex; gap:8px 12px; align-items:center; flex-wrap:wrap; justify-content:flex-end; align-content:center; }}
.legend-item {{ color:var(--secondary); font-size:11px; white-space:nowrap; }}
.legend-line {{ display:inline-block; width:34px; border-top:4px solid var(--secondary); border-radius:999px; vertical-align:middle; margin-right:6px; }}
.legend-line.edge-copy {{ border-color:var(--copy); }}
.legend-line.edge-rename {{ border-color:var(--rename); }}
.legend-line.edge-transform {{ border-color:var(--transform-rule); }}
.legend-line.edge-derive {{ border-color:var(--derive); }}
.legend-line.edge-merge {{ border-color:var(--merge); }}
.legend-line.edge-fallback {{ border-color:var(--fallback); }}
.legend-line.edge-pair {{ border-color:var(--pair); }}
.legend-line.edge-preserve {{ border-color:var(--preserve); }}
.legend-line.edge-drop {{ border-color:var(--risk); }}
.legend-line.edge-synthetic {{ border-color:var(--warning); }}
.filter-summary {{ grid-column:1 / -1; padding-top:2px; color:var(--secondary); font-size:12px; }}
.workspace {{ display:grid; grid-template-columns:minmax(0,1fr) 300px; border:1px solid var(--border); border-top:0; background:var(--surface); min-height:720px; }}
.map-viewport {{
  position:relative; overflow:hidden; padding:0; min-width:0; background-color:var(--surface-muted);
  background-image:radial-gradient(var(--border) .8px, transparent .8px); background-size:18px 18px;
  touch-action:none; cursor:grab; user-select:none;
}}
.map-viewport.dragging {{ cursor:grabbing; }}
.canvas-hud {{
  position:absolute; z-index:10; left:12px; right:12px; top:12px; display:flex; align-items:center;
  justify-content:space-between; gap:12px; pointer-events:none;
}}
.canvas-panel {{
  display:flex; align-items:center; gap:6px; padding:6px; border:1px solid var(--border);
  border-radius:9px; background:color-mix(in srgb, var(--surface) 94%, transparent);
  box-shadow:var(--shadow); pointer-events:auto; backdrop-filter:blur(6px);
}}
.canvas-label {{ color:var(--secondary); font-size:11px; font-weight:650; padding:0 3px; }}
.canvas-value {{ min-width:42px; text-align:right; color:var(--secondary); font:11px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
.canvas-control {{ min-height:30px; border-radius:6px; padding:4px 8px; font-size:12px; }}
input[type="range"].canvas-range {{ width:112px; min-height:30px; padding:0; accent-color:var(--target); border:0; background:transparent; }}
.canvas-tip {{
  color:var(--secondary); font-size:11px; padding:6px 9px; border:1px solid var(--border); border-radius:7px;
  background:color-mix(in srgb, var(--surface) 92%, transparent); pointer-events:none;
}}
.map-shell {{
  position:absolute; left:0; top:0; min-width:1120px; min-height:680px; padding:74px 18px 18px; isolation:isolate;
  transform-origin:0 0; will-change:transform;
}}
.map-grid {{
  display:grid; grid-template-columns:repeat(3,minmax(320px,1fr)); gap:var(--table-gap,180px);
  position:relative; z-index:2;
}}
.stage {{ min-width:0; }}
.stage-layer {{ height:42px; padding:0 2px 6px; color:var(--tertiary); font-size:11px; font-weight:700; letter-spacing:.08em; }}
.stage-tables {{ display:flex; flex-direction:column; gap:12px; }}
.table-card {{ min-width:0; }}
.stage-head {{
  width:100%; height:68px; padding:10px 12px; border:1px solid var(--border); border-bottom:3px solid var(--stage-color);
  border-radius:var(--radius-lg) var(--radius-lg) 0 0; background:var(--surface); text-align:left; display:block;
}}
.stage-head:hover {{ border-color:var(--stage-color); }}
.stage-head-row {{ display:flex; justify-content:space-between; align-items:center; gap:8px; }}
.stage-toggle {{ color:var(--secondary); font-size:11px; white-space:nowrap; }}
.stage-head .index {{ color:var(--tertiary); font-size:11px; font-weight:700; letter-spacing:.08em; }}
.stage-head h2 {{ font-size:14px; margin:1px 0 0; }}
.table-card.collapsed .stage-head {{ border-radius:var(--radius-lg); }}
.field-list {{ display:flex; flex-direction:column; gap:7px; padding:9px; border:1px solid var(--border); border-top:0; border-radius:0 0 var(--radius-lg) var(--radius-lg); background:var(--surface-muted); min-height:560px; }}
.table-card.collapsed .field-list {{ min-height:0; padding:12px; border-radius:0 0 var(--radius-lg) var(--radius-lg); }}
.collapsed-summary {{ color:var(--secondary); font-size:12px; text-align:left; }}
.field {{
  width:100%; text-align:left; border:1px solid var(--border); border-radius:7px;
  background:var(--surface-raised); padding:8px 9px; box-shadow:var(--shadow);
  transition:opacity .15s, border-color .15s, transform .15s;
}}
.field:hover {{ border-color:var(--strong); transform:translateY(-1px); }}
.field.search-hit {{ border-color:var(--warning); box-shadow:0 0 0 2px color-mix(in srgb, var(--warning) 20%, transparent); }}
.field.selected {{ border-color:var(--target); box-shadow:0 0 0 2px color-mix(in srgb, var(--target) 18%, transparent); }}
.field.related {{ border-color:var(--target); opacity:1; }}
.map-shell.has-focus .field:not(.related):not(.search-hit):not(.selected) {{ opacity:.26; }}
.map-shell.has-focus .stage-head:not(.related) {{ opacity:.48; }}
.stage-head.related {{ box-shadow:0 0 0 2px color-mix(in srgb, var(--target) 20%, transparent); opacity:1 !important; }}
.path {{ display:block; font:600 12px/1.35 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; overflow-wrap:anywhere; }}
.meta {{ display:flex; gap:6px; margin-top:4px; align-items:center; color:var(--secondary); font-size:11px; }}
.tag {{ border:1px solid var(--border); border-radius:999px; padding:0 5px; color:var(--secondary); }}
.tag.required {{ color:var(--warning); border-color:color-mix(in srgb, var(--warning) 45%, var(--border)); }}
.edge-layer {{ position:absolute; inset:0; z-index:1; pointer-events:none; overflow:visible; }}
.edge {{ fill:none; stroke-width:2.6; opacity:.82; transition:opacity .15s, stroke-width .15s; }}
.edge-hit {{ fill:none; stroke:transparent; stroke-width:14; pointer-events:stroke; cursor:pointer; }}
.edge-group:hover .edge {{ opacity:1; stroke-width:4.2; }}
.edge-group.related .edge {{ opacity:1; stroke-width:4.2; }}
.edge-group.selected .edge {{ opacity:1; stroke-width:5; }}
.map-shell.has-focus .edge-group:not(.related):not(.selected) .edge {{ opacity:.1; }}
.edge-copy {{ stroke:var(--copy); }}
.edge-rename {{ stroke:var(--rename); }}
.edge-transform {{ stroke:var(--transform-rule); }}
.edge-derive {{ stroke:var(--derive); }}
.edge-merge {{ stroke:var(--merge); }}
.edge-fallback {{ stroke:var(--fallback); }}
.edge-pair {{ stroke:var(--pair); }}
.edge-preserve {{ stroke:var(--preserve); stroke-dasharray:7 5; }}
.edge-drop {{ stroke:var(--risk); stroke-dasharray:7 5; }}
.edge-synthetic {{ stroke:var(--warning); stroke-dasharray:3 4; }}
.edge-aggregate {{ stroke:var(--aggregate); stroke-width:3.6; stroke-dasharray:0; }}
.edge-count {{
  fill:var(--surface); stroke:var(--border); stroke-width:1; paint-order:stroke; font:700 11px Inter, sans-serif;
}}
.edge-count-text {{ fill:var(--text); font:700 11px Inter, sans-serif; pointer-events:none; }}
.map-shell.flow-on .edge {{ stroke-dasharray:9 7; animation:flow 1.2s linear infinite; }}
@keyframes flow {{ to {{ stroke-dashoffset:-32; }} }}
.inspector {{ border-left:1px solid var(--border); padding:16px; background:var(--surface); position:sticky; top:0; height:fit-content; min-height:720px; }}
.inspector h2 {{ font-size:13px; margin:0 0 10px; }}
.empty {{ color:var(--secondary); font-size:12px; }}
.detail-title {{ font:700 13px/1.4 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; overflow-wrap:anywhere; }}
.detail-rule {{ display:inline-block; margin:8px 0; padding:2px 7px; border:1px solid var(--border); border-radius:999px; color:var(--transform); font-size:11px; }}
.detail-copy {{ color:var(--secondary); font-size:12px; }}
.evidence {{ margin-top:12px; padding:9px; background:var(--surface-muted); border-radius:7px; font-size:11px; color:var(--secondary); overflow-wrap:anywhere; }}
.relation-section {{ margin-top:14px; }}
.relation-heading {{ display:flex; align-items:center; justify-content:space-between; gap:8px; margin:0 0 6px; }}
.relation-heading h3 {{ margin:0; font-size:12px; line-height:1.3; }}
.relation-count {{ color:var(--tertiary); font:11px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
.relation-list {{ margin:0; padding:0; list-style:none; display:grid; gap:6px; }}
.relation-list li {{ padding:0; }}
.relation-card {{
  width:100%; text-align:left; padding:8px; border:1px solid var(--border); border-radius:7px;
  background:var(--surface-raised); color:var(--secondary); font:11px/1.45 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  overflow-wrap:anywhere;
}}
.relation-card:hover {{ border-color:var(--target); color:var(--text); }}
.relation-path {{ display:block; color:var(--text); font-weight:650; }}
.relation-meta {{ display:block; margin-top:3px; color:var(--tertiary); }}
.relation-rule {{ color:var(--transform); font-weight:650; }}
.relation-empty {{ padding:8px; border:1px dashed var(--border); border-radius:7px; color:var(--tertiary); font-size:11px; }}
.notes {{ margin-top:16px; display:grid; gap:8px; }}
.note {{ border:1px solid var(--border); border-left:3px solid var(--warning); border-radius:7px; background:var(--surface); padding:9px 11px; color:var(--secondary); font-size:12px; }}
.note.info {{ border-left-color:var(--target); }}
.footer {{ margin-top:12px; color:var(--tertiary); font-size:11px; }}
@media (max-width:1000px) {{
  .page {{ padding:16px; }}
  .workspace {{ grid-template-columns:minmax(0,1fr); }}
  .inspector {{ border-left:0; border-top:1px solid var(--border); min-height:220px; position:static; }}
  .toolbar {{ grid-template-columns:1fr 1fr; }}
  .legend {{ grid-column:1 / -1; justify-content:flex-start; }}
  .filter-summary {{ grid-column:1 / -1; }}
  .canvas-hud {{ flex-direction:column; align-items:flex-start; right:auto; }}
  .canvas-tip {{ display:none; }}
}}
@media (max-width:640px) {{
  .hero {{ flex-direction:column; }}
  .stats {{ grid-template-columns:1fr 1fr; }}
  .toolbar {{ grid-template-columns:1fr; }}
  .legend {{ grid-column:auto; }}
  .canvas-panel:last-child {{ display:none; }}
}}
@media (prefers-reduced-motion:reduce) {{
  .map-shell.flow-on .edge {{ animation:none; stroke-dasharray:none; }}
  .field {{ transition:none; }}
}}
</style>
</head>
<body>
<main class="page">
  <header class="hero">
    <div>
      <div class="eyebrow">Field lineage</div>
      <h1>{title}</h1>
      <p class="subtitle">{subtitle}</p>
    </div>
    <div class="header-actions">
      <button class="button" id="collapseButton">全部折叠</button>
      <button class="button" id="flowButton" aria-pressed="false">播放映射</button>
      <button class="button" id="themeButton" aria-label="切换明暗主题">主题</button>
    </div>
  </header>
  <section class="stats" id="stats"></section>
  <section class="toolbar" aria-label="映射筛选">
    <label class="control-group">
      <span class="control-label">映射场景（筛选规则）</span>
      <select class="control" id="groupSelect" aria-label="选择映射场景"></select>
      <span class="control-help">只保留带有当前场景标签的映射边</span>
    </label>
    <label class="control-group">
      <span class="control-label">定位字段（不删除规则）</span>
      <input class="control" id="searchInput" type="search" placeholder="输入字段路径，例如 session_id" aria-label="定位字段">
      <span class="control-help">命中的字段加黄框；图中规则和其他字段仍保留</span>
    </label>
    <div class="legend" id="legend" aria-label="规则图例"></div>
    <div class="filter-summary" id="filterSummary" role="status"></div>
  </section>
  <section class="workspace">
    <div class="map-viewport" id="mapViewport" aria-label="可平移和缩放的字段映射画布">
      <div class="canvas-hud">
        <div class="canvas-panel">
          <span class="canvas-label">表间距</span>
          <button class="canvas-control" type="button" data-gap="96">紧凑</button>
          <button class="canvas-control" type="button" data-gap="180">标准</button>
          <button class="canvas-control" type="button" data-gap="300">宽松</button>
          <input class="canvas-range" id="gapRange" type="range" min="72" max="360" step="12" value="180" aria-label="调整表和表之间的间距">
          <span class="canvas-value" id="gapValue">180px</span>
        </div>
        <div class="canvas-panel">
          <button class="canvas-control" type="button" id="zoomOut" aria-label="缩小画布">−</button>
          <button class="canvas-control" type="button" id="zoomReset" aria-label="恢复 100% 缩放">100%</button>
          <button class="canvas-control" type="button" id="zoomIn" aria-label="放大画布">＋</button>
          <button class="canvas-control" type="button" id="fitView">适应视图</button>
        </div>
      </div>
      <div class="canvas-tip" style="position:absolute;z-index:9;left:12px;bottom:12px">拖动画布空白区域平移 · Ctrl/⌘ + 滚轮缩放</div>
      <div class="map-shell" id="mapShell">
        <svg class="edge-layer" id="edgeLayer" aria-hidden="true"></svg>
        <div class="map-grid" id="mapGrid"></div>
      </div>
    </div>
    <aside class="inspector" id="inspector">
      <h2>映射明细</h2>
      <div class="empty">点击字段或连线查看规则、转换细节和证据。</div>
    </aside>
  </section>
  <section class="notes" id="notes"></section>
  <div class="footer">线条表达已声明的数据流；未显示的字段不会自动视为丢失。样例仅用于验证观察形态，不替代源端契约。</div>
</main>
<script>
const model={data};
const ruleNames={{
  copy:"copy · 复制", rename:"rename · 重命名", transform:"transform · 格式转换",
  derive:"derive · 推导", merge:"merge · 汇聚", fallback:"fallback · 回退",
  pair:"pair · 配对", preserve:"preserve · 原文保全",
  drop:"drop · 丢弃", synthetic:"synthetic · 常量/合成"
}};
const colors={{source:"var(--source)",transform:"var(--transform)",target:"var(--target)"}};
const fieldById=new Map(model.fields.map(f=>[f.id,f]));
const stageById=new Map(model.stages.map(stage=>[stage.id,stage]));
const edgeById=new Map(model.edges.map(e=>[e.id,e]));
const groupById=new Map(model.groups.map(g=>[g.id,g]));
const explicitTables=(model.tables || []).map(table=>({{...table}}));
const tableById=new Map(explicitTables.map(table=>[table.id,table]));
for(const stage of model.stages) {{
  const needsImplicit=model.fields.some(field=>field.stage===stage.id && !field.table);
  if(needsImplicit) {{
    const table={{id:`stage:${{stage.id}}`,stage:stage.id,label:stage.label,implicit:true}};
    tableById.set(table.id,table);
  }}
}}
const tables=[...tableById.values()];
const mapViewport=document.getElementById("mapViewport");
const mapShell=document.getElementById("mapShell");
const mapGrid=document.getElementById("mapGrid");
const edgeLayer=document.getElementById("edgeLayer");
const inspector=document.getElementById("inspector");
const groupSelect=document.getElementById("groupSelect");
const searchInput=document.getElementById("searchInput");
let selectedEdge=null;
let selectedField=null;
let hoveredField=null;
let hoveredEdgeIds=[];
let renderedGroups=[];
const collapsedTables=new Set();
let currentGroup=model.groups[0]?.id || "all";
let canvasZoom=1;
let canvasPanX=0;
let canvasPanY=0;
let tableGap=180;
let pointerPan=null;

function esc(value) {{
  return String(value ?? "").replace(/[&<>"']/g,ch=>({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}})[ch]);
}}
function visibleEdges() {{
  return model.edges.filter(e=>currentGroup==="all" || (e.tags || []).includes(currentGroup));
}}
function renderStats() {{
  const observed=model.stats || [
    {{label:"阶段",value:model.stages.length}},
    {{label:"字段节点",value:model.fields.length}},
    {{label:"映射规则",value:model.edges.length}},
    {{label:"事件分组",value:model.groups.length}}
  ];
  document.getElementById("stats").innerHTML=observed.map(s=>`<div class="stat"><strong>${{esc(s.value)}}</strong><span>${{esc(s.label)}}</span></div>`).join("");
}}
function renderControls() {{
  const allCount=model.edges.length;
  groupSelect.innerHTML=[
    `<option value="all">全部映射场景 · ${{allCount}} 条规则</option>`,
    ...model.groups.map(g=>{{
      const count=model.edges.filter(e=>(e.tags || []).includes(g.id)).length;
      return `<option value="${{esc(g.id)}}">${{esc(g.label)}} · ${{count}} 条规则</option>`;
    }})
  ].join("");
  if(currentGroup!=="all" && !groupById.has(currentGroup)) currentGroup=model.groups[0]?.id || "all";
  groupSelect.value=currentGroup;
  const visibleRules=[...new Set(visibleEdges().map(e=>e.rule))];
  document.getElementById("legend").innerHTML=visibleRules.map(rule=>`<span class="legend-item"><i class="legend-line edge-${{rule}}"></i>${{esc(ruleNames[rule])}}</span>`).join("");
  const selectedGroup=groupById.get(currentGroup);
  const edges=visibleEdges();
  const fields=new Set(edges.flatMap(e=>[e.from,e.to]));
  document.getElementById("filterSummary").textContent=currentGroup==="all"
    ? `当前显示全部映射场景：${{edges.length}} 条规则、${{fields.size}} 个字段。`
    : `当前按 edge.tags 包含“${{selectedGroup.label}}”筛选；保留 ${{edges.length}} 条规则、${{fields.size}} 个字段。${{selectedGroup.description || ""}}`;
}}
function fieldTableId(field) {{
  return field.table || `stage:${{field.stage}}`;
}}
function tableFields(tableId, relevant) {{
  return model.fields.filter(field=>fieldTableId(field)===tableId && relevant.has(field.id));
}}
function toggleTable(tableId) {{
  if(collapsedTables.has(tableId)) collapsedTables.delete(tableId);
  else collapsedTables.add(tableId);
  selectedEdge=null;
  hoveredEdgeIds=[];
  renderGrid();
}}
function setTableGap(value) {{
  tableGap=Math.max(72,Math.min(360,Math.round(Number(value))));
  document.getElementById("gapRange").value=String(tableGap);
  document.getElementById("gapValue").textContent=`${{tableGap}}px`;
  mapShell.style.setProperty("--table-gap",`${{tableGap}}px`);
  document.querySelectorAll("[data-gap]").forEach(button=>{{
    button.setAttribute("aria-pressed",String(Number(button.dataset.gap)===tableGap));
  }});
  updateCanvasGeometry();
}}
function updateCanvasGeometry() {{
  const tableWidth=320;
  const minWidth=(model.stages.length*tableWidth)+((model.stages.length-1)*tableGap)+36;
  mapShell.style.minWidth=`${{Math.max(720,minWidth)}}px`;
  updateCanvasTransform(false);
  requestAnimationFrame(drawEdges);
}}
function clampPan() {{
  const scaledWidth=mapShell.clientWidth*canvasZoom;
  const scaledHeight=mapShell.clientHeight*canvasZoom;
  const margin=120;
  canvasPanX=Math.min(margin,Math.max(mapViewport.clientWidth-scaledWidth-margin,canvasPanX));
  canvasPanY=Math.min(margin,Math.max(mapViewport.clientHeight-scaledHeight-margin,canvasPanY));
}}
function updateCanvasTransform(clamp=true) {{
  if(clamp) clampPan();
  mapShell.style.transform=`translate(${{canvasPanX}}px, ${{canvasPanY}}px) scale(${{canvasZoom}})`;
  document.getElementById("zoomReset").textContent=`${{Math.round(canvasZoom*100)}}%`;
  requestAnimationFrame(drawEdges);
}}
function setZoom(nextZoom, anchorX=mapViewport.clientWidth/2, anchorY=mapViewport.clientHeight/2) {{
  const next=Math.max(.4,Math.min(2,Math.round(nextZoom*100)/100));
  const ratio=next/canvasZoom;
  canvasPanX=anchorX-(anchorX-canvasPanX)*ratio;
  canvasPanY=anchorY-(anchorY-canvasPanY)*ratio;
  canvasZoom=next;
  updateCanvasTransform();
}}
function fitCanvas() {{
  const availableWidth=Math.max(100,mapViewport.clientWidth-32);
  const availableHeight=Math.max(100,mapViewport.clientHeight-32);
  canvasZoom=Math.max(.4,Math.min(1.25,Math.min(availableWidth/mapShell.clientWidth,availableHeight/mapShell.clientHeight)));
  canvasPanX=(mapViewport.clientWidth-mapShell.clientWidth*canvasZoom)/2;
  canvasPanY=16;
  updateCanvasTransform(false);
}}
function renderGrid() {{
  const edges=visibleEdges();
  const relevant=new Set(edges.flatMap(e=>[e.from,e.to]));
  mapGrid.style.gridTemplateColumns=`repeat(${{model.stages.length}},minmax(320px,1fr))`;
  mapGrid.innerHTML=model.stages.map((stage,index)=>{{
    const stageTables=tables.filter(table=>table.stage===stage.id);
    const cards=stageTables.map(table=>{{
      const fields=tableFields(table.id,relevant);
      const collapsed=collapsedTables.has(table.id);
      const rows=fields.map(f=>`
        <button class="field ${{selectedField===f.id?"selected":""}}" data-field-id="${{esc(f.id)}}" title="${{esc(f.note || f.path)}}">
          <span class="path">${{esc(f.path)}}: ${{esc(f.type)}}</span>
          <span class="meta">${{f.required?'<span class="tag required">required</span>':""}}<span>${{esc(f.sample_shape || stage.kind)}}</span></span>
        </button>`).join("");
      return `<section class="table-card ${{collapsed?"collapsed":""}}" data-table="${{esc(table.id)}}">
        <button class="stage-head" type="button" data-table-toggle="${{esc(table.id)}}" data-table-anchor="${{esc(table.id)}}" aria-expanded="${{!collapsed}}" title="点击切换表级/字段级连线">
          <div class="stage-head-row">
            <h2>${{esc(table.label)}}</h2>
            <span class="stage-toggle">${{collapsed?"▸ 展开字段":"▾ 折叠字段"}}</span>
          </div>
          <div class="index">${{fields.length}} 个字段</div>
        </button>
        <div class="field-list">${{collapsed
          ? `<div class="collapsed-summary"><strong>表级视图</strong><br>${{fields.length}} 个相关字段已折叠；此表对外只显示聚合连线。<br>点击表头恢复字段级映射。</div>`
          : rows || '<span class="empty">当前场景无字段</span>'}}</div>
      </section>`;
    }}).join("");
    return `<section class="stage" data-stage="${{esc(stage.id)}}" style="--stage-color:${{colors[stage.kind]}}">
      <div class="stage-layer">${{String(index+1).padStart(2,"0")}} · ${{stage.kind.toUpperCase()}}</div>
      <div class="stage-tables">${{cards}}</div>
    </section>`;
  }}).join("");
  document.getElementById("collapseButton").textContent=collapsedTables.size===tables.length?"全部展开":"全部折叠";
  mapGrid.querySelectorAll("[data-table-toggle]").forEach(node=>node.addEventListener("click",()=>toggleTable(node.dataset.tableToggle)));
  mapGrid.querySelectorAll("[data-field-id]").forEach(node=>{{
    node.addEventListener("click",()=>showField(node.dataset.fieldId));
    node.addEventListener("mouseenter",()=>{{hoveredField=node.dataset.fieldId;applyHighlight();}});
    node.addEventListener("mouseleave",()=>{{hoveredField=null;applyHighlight();}});
  }});
  applySearch();
  updateCanvasGeometry();
  requestAnimationFrame(drawEdges);
}}
function fieldPoint(fieldId, side) {{
  const node=[...mapGrid.querySelectorAll("[data-field-id]")].find(n=>n.dataset.fieldId===fieldId);
  if(!node) return null;
  const card=node.getBoundingClientRect();
  const shell=mapShell.getBoundingClientRect();
  return {{x:((side==="left"?card.left:card.right)-shell.left)/canvasZoom,y:(card.top+card.height/2-shell.top)/canvasZoom}};
}}
function tablePoint(tableId, side) {{
  const node=[...mapGrid.querySelectorAll("[data-table-anchor]")].find(n=>n.dataset.tableAnchor===tableId);
  if(!node) return null;
  const card=node.getBoundingClientRect();
  const shell=mapShell.getBoundingClientRect();
  return {{x:((side==="left"?card.left:card.right)-shell.left)/canvasZoom,y:(card.top+card.height/2-shell.top)/canvasZoom}};
}}
function endpointFor(fieldId, side) {{
  const field=fieldById.get(fieldId);
  const tableId=fieldTableId(field);
  return collapsedTables.has(tableId)
    ? {{nodeId:`table:${{tableId}}`, ...tablePoint(tableId,side)}}
    : {{nodeId:fieldId, ...fieldPoint(fieldId,side)}};
}}
function curvePath(from,to) {{
  const distance=Math.max(48,(to.x-from.x)*.46);
  return `M ${{from.x}} ${{from.y}} C ${{from.x+distance}} ${{from.y}}, ${{to.x-distance}} ${{to.y}}, ${{to.x}} ${{to.y}}`;
}}
function drawEdges() {{
  edgeLayer.setAttribute("width",mapShell.clientWidth);
  edgeLayer.setAttribute("height",mapShell.clientHeight);
  edgeLayer.setAttribute("viewBox",`0 0 ${{mapShell.clientWidth}} ${{mapShell.clientHeight}}`);
  edgeLayer.innerHTML=`<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="context-stroke"/></marker></defs>`;
  renderedGroups=[];
  const grouped=new Map();
  for(const edge of visibleEdges()) {{
    const from=endpointFor(edge.from,"right");
    const to=endpointFor(edge.to,"left");
    if(!from || !to || from.x==null || to.x==null) continue;
    const key=`${{from.nodeId}}→${{to.nodeId}}`;
    if(!grouped.has(key)) grouped.set(key,{{from,to,edges:[],nodeKey:key}});
    grouped.get(key).edges.push(edge);
  }}
  for(const groupData of grouped.values()) {{
    const edges=groupData.edges;
    const a=groupData.from, b=groupData.to;
    const path=curvePath(a,b);
    const group=document.createElementNS("http://www.w3.org/2000/svg","g");
    group.classList.add("edge-group");
    const ids=edges.map(e=>e.id);
    const rules=[...new Set(edges.map(e=>e.rule))];
    const aggregate=edges.length>1 || groupData.nodeKey.startsWith("table:") || groupData.nodeKey.includes("→table:");
    const rule=aggregate?"aggregate":edges[0].rule;
    group.dataset.edgeIds=JSON.stringify(ids);
    group.innerHTML=`<path class="edge edge-${{rule}}" d="${{path}}" marker-end="url(#arrow)"></path>
      <path class="edge-hit" d="${{path}}"></path>
      ${{aggregate?`<g transform="translate(${{
        (a.x+b.x)/2
      }} ${{(a.y+b.y)/2}})"><rect class="edge-count" x="-13" y="-10" width="26" height="20" rx="10"></rect><text class="edge-count-text" text-anchor="middle" dominant-baseline="central" x="0" y="0">${{edges.length}}</text></g>`:""}}`;
    group.addEventListener("click",()=>ids.length===1?showEdge(ids[0]):showEdgeGroup(ids));
    group.addEventListener("mouseenter",()=>{{hoveredEdgeIds=ids;applyHighlight();}});
    group.addEventListener("mouseleave",()=>{{hoveredEdgeIds=[];applyHighlight();}});
    edgeLayer.appendChild(group);
    renderedGroups.push({{element:group,ids,rules,from:a.nodeId,to:b.nodeId}});
  }}
  applyHighlight();
}}
function showField(fieldId) {{
  const isClearing=selectedField===fieldId;
  selectedField=isClearing?null:fieldId;
  selectedEdge=null;
  hoveredField=null;
  if(isClearing) {{
    inspector.innerHTML='<h2>映射明细</h2><div class="empty">点击字段或连线查看规则、转换细节和证据。</div>';
    applyHighlight();
    return;
  }}
  const field=fieldById.get(fieldId);
  const incoming=visibleEdges().filter(e=>e.to===fieldId);
  const outgoing=visibleEdges().filter(e=>e.from===fieldId);
  const lineage=fieldLineage(fieldId);
  const upstream=directionalFields(fieldId,"incoming");
  const downstream=directionalFields(fieldId,"outgoing");
  const finalTargetFields=[...downstream.fields].filter(id=>stageById.get(fieldById.get(id).stage)?.kind==="target");
  if(stageById.get(field.stage)?.kind==="target") finalTargetFields.push(fieldId);
  const sourceFields=[...upstream.fields].filter(id=>stageById.get(fieldById.get(id).stage)?.kind==="source");
  const associated=[...lineage.fields].filter(id=>id!==fieldId && !upstream.fields.has(id) && !downstream.fields.has(id));
  inspector.innerHTML=`<h2>字段明细</h2>
    <div class="detail-title">${{esc(field.path)}}: ${{esc(field.type)}}</div>
    <p class="detail-copy">${{esc(field.note || "没有补充说明。")}}</p>
    <div class="evidence">Stage: ${{esc(field.stage)}}<br>Shape: ${{esc(field.sample_shape || "value")}}${{field.required?"<br>Required: yes":""}}<br>关联图：${{lineage.fields.size}} 个字段 · ${{lineage.edges.size}} 条规则</div>
    ${{renderRelationSection("入边 · Direct incoming",incoming,incoming.length,"from")}}
    ${{renderRelationSection("出边 / 直接 Target",outgoing,outgoing.length,"to")}}
    ${{renderFieldSection("上游来源 · Source",sourceFields,"source")}}
    ${{renderFieldSection("最终 Target",finalTargetFields,"target")}}
    ${{renderFieldSection("关联字段 · Associated",associated,"associated")}}`;
  inspector.querySelectorAll("[data-focus-field]").forEach(button=>{{
    button.addEventListener("click",()=>focusField(button.dataset.focusField));
  }});
  applyHighlight();
}}
function directionalFields(fieldId,direction) {{
  const fields=new Set();
  const edges=new Set();
  const queue=[fieldId];
  while(queue.length) {{
    const current=queue.shift();
    for(const edge of visibleEdges()) {{
      const match=direction==="incoming"?edge.to===current:edge.from===current;
      if(!match) continue;
      const next=direction==="incoming"?edge.from:edge.to;
      if(!fields.has(next)) {{ fields.add(next); queue.push(next); }}
      edges.add(edge.id);
    }}
  }}
  fields.delete(fieldId);
  return {{fields,edges}};
}}
function renderRelationSection(title,edges,count,side) {{
  return `<section class="relation-section">
    <div class="relation-heading"><h3>${{esc(title)}}</h3><span class="relation-count">${{count}}</span></div>
    ${{edges.length?`<ul class="relation-list">${{edges.slice(0,24).map(edge=>{{
      const relatedId=edge[side];
      const related=fieldById.get(relatedId);
      return `<li><button class="relation-card" type="button" data-focus-field="${{esc(relatedId)}}">
        <span class="relation-path">${{esc(related.path)}}</span>
        <span class="relation-meta">${{esc(related.stage)}} · <span class="relation-rule">${{esc(ruleNames[edge.rule] || edge.rule)}}</span></span>
        <span class="relation-meta">${{esc(edge.label)}}</span>
      </button></li>`;
    }}).join("")}}</ul>`:'<div class="relation-empty">当前场景没有此方向关系</div>'}}
  </section>`;
}}
function renderFieldSection(title,fieldIds,kind) {{
  const ids=[...fieldIds];
  const label=kind==="source"?"source":kind==="target"?"target":"related";
  return `<section class="relation-section">
    <div class="relation-heading"><h3>${{esc(title)}}</h3><span class="relation-count">${{ids.length}}</span></div>
    ${{ids.length?`<ul class="relation-list">${{ids.slice(0,24).map(id=>{{
      const field=fieldById.get(id);
      const table=tableById.get(fieldTableId(field));
      return `<li><button class="relation-card" type="button" data-focus-field="${{esc(id)}}">
        <span class="relation-path">${{esc(field.path)}}</span>
        <span class="relation-meta">${{esc(field.stage)}} · ${{esc(table?.label || label)}}</span>
      </button></li>`;
    }}).join("")}}</ul>`:'<div class="relation-empty">当前场景没有可继续追踪的字段</div>'}}
  </section>`;
}}
function focusField(fieldId) {{
  const tableId=fieldTableId(fieldById.get(fieldId));
  collapsedTables.delete(tableId);
  selectedField=null;
  selectedEdge=null;
  renderGrid();
  requestAnimationFrame(()=>{{
    showField(fieldId);
    const node=[...mapGrid.querySelectorAll("[data-field-id]")].find(item=>item.dataset.fieldId===fieldId);
    node?.scrollIntoView({{block:"center",inline:"center",behavior:"smooth"}});
  }});
}}
function showEdge(edgeId) {{
  selectedEdge=edgeId; selectedField=null;
  hoveredEdgeIds=[];
  const edge=edgeById.get(edgeId);
  inspector.innerHTML=`<h2>转换规则</h2>
    <div class="detail-title">${{esc(edge.from)}}<br>→ ${{esc(edge.to)}}</div>
    <span class="detail-rule">${{esc(ruleNames[edge.rule] || edge.rule)}}</span>
    <p class="detail-copy"><strong>${{esc(edge.label)}}</strong></p>
    <p class="detail-copy">${{esc(edge.detail)}}</p>
    <div class="evidence"><strong>Evidence</strong><br>${{esc(edge.evidence)}}<br><br><strong>Scene tags</strong><br>${{esc((edge.tags || []).join(", ") || "all")}}</div>`;
  applyHighlight();
}}
function showEdgeGroup(edgeIds) {{
  selectedEdge=null;
  selectedField=null;
  hoveredEdgeIds=edgeIds;
  const edges=edgeIds.map(id=>edgeById.get(id));
  const rules=[...new Set(edges.map(e=>e.rule))];
  inspector.innerHTML=`<h2>表级聚合映射</h2>
    <div class="detail-title">${{esc(fieldById.get(edges[0].from).stage)}} → ${{esc(fieldById.get(edges[0].to).stage)}}</div>
    <p class="detail-copy">此连线聚合 ${{edges.length}} 条字段规则；展开对应阶段表头即可查看每个具体字段。</p>
    <div class="evidence"><strong>规则类型</strong><br>${{esc(rules.map(r=>ruleNames[r]).join(" / "))}}</div>
    <ul class="relation-list">${{edges.slice(0,20).map(e=>`<li>${{esc(fieldById.get(e.from).path)}} → ${{esc(fieldById.get(e.to).path)}} · ${{esc(ruleNames[e.rule])}}</li>`).join("")}}</ul>`;
  applyHighlight();
}}
function fieldLineage(fieldId) {{
  const fields=new Set([fieldId]);
  const edges=new Set();
  let changed=true;
  while(changed) {{
    changed=false;
    for(const edge of visibleEdges()) {{
      if(fields.has(edge.from) || fields.has(edge.to)) {{
        if(!edges.has(edge.id)) {{ edges.add(edge.id); changed=true; }}
        if(!fields.has(edge.from)) {{ fields.add(edge.from); changed=true; }}
        if(!fields.has(edge.to)) {{ fields.add(edge.to); changed=true; }}
      }}
    }}
  }}
  return {{fields,edges}};
}}
function activeRelation() {{
  if(selectedEdge) return {{fields:new Set([edgeById.get(selectedEdge).from,edgeById.get(selectedEdge).to]),edges:new Set([selectedEdge])}};
  if(selectedField) return fieldLineage(selectedField);
  if(hoveredField) return fieldLineage(hoveredField);
  if(hoveredEdgeIds.length) {{
    const fields=new Set();
    for(const id of hoveredEdgeIds) {{ fields.add(edgeById.get(id).from); fields.add(edgeById.get(id).to); }}
    return {{fields,edges:new Set(hoveredEdgeIds)}};
  }}
  return {{fields:new Set(),edges:new Set()}};
}}
function applyHighlight() {{
  const active=activeRelation();
  const focused=active.edges.size>0;
  mapShell.classList.toggle("has-focus",focused);
  mapGrid.querySelectorAll("[data-field-id]").forEach(node=>node.classList.toggle("related",active.fields.has(node.dataset.fieldId)));
  mapGrid.querySelectorAll("[data-field-id]").forEach(node=>node.classList.toggle("selected",node.dataset.fieldId===selectedField));
  mapGrid.querySelectorAll("[data-table-anchor]").forEach(node=>{{
    const tableId=node.dataset.tableAnchor;
    const related=[...active.fields].some(id=>fieldTableId(fieldById.get(id))===tableId);
    node.classList.toggle("related",focused && related);
  }});
  for(const group of renderedGroups) {{
    group.element.classList.toggle("related",group.ids.some(id=>active.edges.has(id)));
    group.element.classList.toggle("selected",Boolean(selectedEdge && group.ids.includes(selectedEdge)));
  }}
}}
function applySearch() {{
  const query=searchInput.value.trim().toLowerCase();
  mapGrid.querySelectorAll("[data-field-id]").forEach(node=>{{
    const f=fieldById.get(node.dataset.fieldId);
    const text=`${{f.path}} ${{f.type}} ${{f.note || ""}}`.toLowerCase();
    node.classList.toggle("search-hit",Boolean(query && text.includes(query)));
  }});
}}
function renderNotes() {{
  const notes=model.notes || [];
  document.getElementById("notes").innerHTML=notes.map(n=>`<div class="note ${{n.kind==="info"?"info":""}}">${{esc(n.text)}}</div>`).join("");
}}
groupSelect.addEventListener("change",event=>{{currentGroup=event.target.value;selectedEdge=null;selectedField=null;hoveredField=null;hoveredEdgeIds=[];renderControls();renderGrid();}});
searchInput.addEventListener("input",applySearch);
document.querySelectorAll("[data-gap]").forEach(button=>button.addEventListener("click",()=>setTableGap(button.dataset.gap)));
document.getElementById("gapRange").addEventListener("input",event=>setTableGap(event.target.value));
document.getElementById("zoomOut").addEventListener("click",()=>setZoom(canvasZoom-.1));
document.getElementById("zoomIn").addEventListener("click",()=>setZoom(canvasZoom+.1));
document.getElementById("zoomReset").addEventListener("click",()=>{{
  canvasZoom=1; canvasPanX=0; canvasPanY=0; updateCanvasTransform(false);
}});
document.getElementById("fitView").addEventListener("click",fitCanvas);
mapViewport.addEventListener("wheel",event=>{{
  if(!(event.ctrlKey || event.metaKey)) return;
  event.preventDefault();
  const rect=mapViewport.getBoundingClientRect();
  const factor=event.deltaY>0?.9:1.1;
  setZoom(canvasZoom*factor,event.clientX-rect.left,event.clientY-rect.top);
}},{{passive:false}});
mapViewport.addEventListener("pointerdown",event=>{{
  if(event.button!==0 || event.target.closest("button,input,select,.edge-group")) return;
  pointerPan={{id:event.pointerId,x:event.clientX,y:event.clientY,panX:canvasPanX,panY:canvasPanY}};
  mapViewport.setPointerCapture(event.pointerId);
  mapViewport.classList.add("dragging");
  event.preventDefault();
}});
mapViewport.addEventListener("pointermove",event=>{{
  if(!pointerPan || pointerPan.id!==event.pointerId) return;
  canvasPanX=pointerPan.panX+event.clientX-pointerPan.x;
  canvasPanY=pointerPan.panY+event.clientY-pointerPan.y;
  updateCanvasTransform();
}});
function endPointerPan(event) {{
  if(!pointerPan || pointerPan.id!==event.pointerId) return;
  pointerPan=null;
  mapViewport.classList.remove("dragging");
  if(mapViewport.hasPointerCapture(event.pointerId)) mapViewport.releasePointerCapture(event.pointerId);
}}
mapViewport.addEventListener("pointerup",endPointerPan);
mapViewport.addEventListener("pointercancel",endPointerPan);
document.getElementById("collapseButton").addEventListener("click",event=>{{
  const shouldCollapse=collapsedTables.size!==tables.length;
  collapsedTables.clear();
  if(shouldCollapse) tables.forEach(table=>collapsedTables.add(table.id));
  event.currentTarget.textContent=shouldCollapse?"全部展开":"全部折叠";
  selectedEdge=null;
  hoveredEdgeIds=[];
  renderGrid();
}});
document.getElementById("flowButton").addEventListener("click",event=>{{
  const active=mapShell.classList.toggle("flow-on");
  event.currentTarget.setAttribute("aria-pressed",String(active));
}});
document.getElementById("themeButton").addEventListener("click",()=>{{
  const next=document.documentElement.dataset.theme==="dark"?"light":"dark";
  document.documentElement.dataset.theme=next;
  try {{ localStorage.setItem("field-map-theme",next); }} catch (_) {{}}
}});
try {{ document.documentElement.dataset.theme=localStorage.getItem("field-map-theme") || "light"; }} catch (_) {{ document.documentElement.dataset.theme="light"; }}
new ResizeObserver(()=>drawEdges()).observe(mapShell);
new ResizeObserver(()=>drawEdges()).observe(mapViewport);
window.addEventListener("resize",drawEdges);
renderStats(); renderControls(); setTableGap(tableGap); renderGrid(); renderNotes();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Render an interactive field-mapping diagram.")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, help="Output HTML path; defaults beside the manifest.")
    args = parser.parse_args()
    manifest_path = args.manifest.resolve()
    model = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(model, dict):
        fail("manifest root must be an object")
    validate(model)
    output = args.output.resolve() if args.output else manifest_path.with_suffix(".html")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render(model), encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
