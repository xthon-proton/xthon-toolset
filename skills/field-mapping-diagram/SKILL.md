---
name: field-mapping-diagram
description: 将 JSON、JSON Schema、DDL、表字段或转换契约整理为字段级映射/血缘图；生成可筛选、可搜索、可播放的本地自包含 HTML，适合 source → canonical → target、ETL、schema migration、事件上报适配器等场景。
---

# Field Mapping Diagram

把“哪些字段来自哪里、经过什么规则、最终落到哪里”画成字段血缘图。只处理本地文件，不上传数据，不依赖托管绘图网站。

## 先判断是否适用

| 问题 | 使用 |
| --- | --- |
| A 的字段如何进入 B，含 rename / transform / fallback / pair / preserve | 本 skill |
| 实体与外键、主键、表间基数 | `sql-to-er-diagram` |
| 系统组件、部署层级、事件生命周期、时序/瀑布图 | `visual-diagrams` |
| 只需要展示两个 JSON 的结构差异 | 先生成 mapping manifest，再用本 skill |

不要把字段映射图伪装成 ERD：字段映射表达数据血缘和转换规则，不表达实体基数。

## 输入

优先读取：

1. 显式转换契约、mapping 文档、adapter 代码。
2. 目标 JSON Schema / 表 DDL。
3. 源 JSON Schema / 表 DDL。
4. JSON、JSONL、CSV 样例，只用于验证字段路径和观察到的形态。

冲突时，显式契约优先。样例中出现的可选字段不自动升级为必填契约；样例中缺少字段不自动认为映射不存在。

不要把敏感样例值写进图。默认只写字段路径、类型、转换规则、事件族和证据位置。

## 产物

每次至少生成：

1. `*.mapping.json`：机器可读的映射清单，也是事实来源。
2. `*.mapping.html`：自包含、可离线打开的交互图。

生成命令（`skill_dir` 是本 `SKILL.md` 所在目录，例如 `.agents/skills/field-mapping-diagram`、`.claude/skills/field-mapping-diagram`，用户级安装则在 `$HOME` 下）：

```bash
skill_dir="<directory containing this SKILL.md>"
python3 "$skill_dir/scripts/render_mapping.py" \
  path/to/example.mapping.json \
  --output path/to/example.mapping.html
```

## Mapping manifest

`version`、`title`、`stages`、`fields`、`edges` 为必填项。

```json
{
  "version": "1",
  "title": "Source → Canonical → Target",
  "subtitle": "字段级转换血缘",
  "stages": [
    {"id": "source", "label": "Source event", "kind": "source"},
    {"id": "canonical", "label": "Canonical event", "kind": "transform"},
    {"id": "target", "label": "Target event", "kind": "target"}
  ],
  "groups": [
    {"id": "overview", "label": "Overview", "description": "关键路径"}
  ],
  "tables": [
    {"id": "source_events", "stage": "source", "label": "events"},
    {"id": "source_users", "stage": "source", "label": "users"}
  ],
  "fields": [
    {
      "id": "source.id",
      "stage": "source",
      "table": "source_events",
      "path": "id",
      "type": "string",
      "required": true,
      "note": "来源事件 ID"
    }
  ],
  "edges": [
    {
      "id": "source-id-to-canonical-id",
      "from": "source.id",
      "to": "canonical.source_event_id",
      "rule": "rename",
      "label": "id → source_event_id",
      "detail": "字段名变化，值不变。",
      "tags": ["overview"],
      "evidence": "docs/contracts/mapping.md §2"
    }
  ],
  "notes": [
    {"kind": "warning", "text": "样例可观察到但尚未形成生产契约。"}
  ]
}
```

`tables` 可选。未声明时，每个 stage 隐式成为一张 table；声明后，同一 stage 可包含多张表，字段用可选的 `table` 指向具体表头。用于多源汇聚时，不要把两个独立来源硬塞进同一字段列表。

字段可用 `sample_shape` 说明数组、对象或引用，但不要嵌入完整 payload。

边的 `rule` 只能使用：

- `copy`：值和语义都不变。
- `rename`：仅字段路径变化。
- `transform`：单位、编码、格式或类型变化。
- `derive`：从事件类型、状态或多个字段推导。
- `merge`：多个字段组合。
- `fallback`：按声明顺序取第一个有效值。
- `pair`：开始/结束或请求/响应通过配对键共享身份。
- `preserve`：未归一化的完整值保留在扩展区。
- `drop`：明确过滤或不进入目标；必须说明原因。
- `synthetic`：目标端固定值或合成值；不得隐藏来源策略。

每条规则都要标 `evidence`；如果来自代码，以 `path:line` 或稳定函数名定位。如果是待确认推断，detail 中显式写 `Unverified` 或 `Proposed`。

## 绘制纪律

1. 列表示阶段，顺序与真实数据流一致。
2. 线从具体字段连到具体字段，不从表框或节点外框随机出发。
3. 同一段映射若跨多个阶段，拆成相邻阶段的边，禁止跨越中间列的“长跳线”。
4. 默认只显示一个事件族或一个 overview；“映射场景”筛选的是 edge 的 `tags`，搜索只定位字段，不隐藏其他规则。
5. 字段行显示 `path: type`；标识符使用等宽字体。
6. 多对一必须逐条连线并在 label 中说明组合顺序。
7. 生命周期 `start/end`、open scope、snapshot、ephemeral drop 视为一等规则，不只画 payload 字段。
8. `extensions.raw` 或 sidecar 引用必须在图中标出，不能让原字段静默消失。
9. 目标 schema 中没有来源的字段必须标 `synthetic`、`unmapped` 或 `missing`。
10. 不用连线数量冒充转换正确性；明确给出未处理字段、有损边界和未观察分支。

## 交互

渲染器内置：

- 事件族 / mapping group 筛选。
- 点击任意表头折叠字段：折叠时同端点映射聚合为带计数的表级连线；展开时恢复字段级连线。
- 悬停或选中字段时，高亮端到端关联字段与映射边，并弱化无关内容。
- 字段侧栏按方向分区：直接入边、出边/直接 Target、上游 Source、最终 Target、关联字段；每项保留规则并可点击定位。
- 字段搜索只加高亮标记，不改变筛选结果。
- 点击单条或聚合连线查看完整规则与证据。
- 画布支持空白区域拖拽平移、Ctrl/⌘ + 滚轮缩放、按钮缩放和“适应视图”。
- 表间距支持 72–360px 拖动调节，也可快速切换紧凑 96px、标准 180px、宽松 300px。
- 映射流动动画开关。
- Light / Dark 主题。
- 小屏水平滚动，移动端保留字段可读性。

动画只表达方向和追踪；关闭时图语义完全不变，并尊重 `prefers-reduced-motion`。

## 验证

渲染器会拒绝：

- 重复 stage、field、edge ID。
- 不存在的 stage 或连线端点。
- 非法 rule。
- 跨越非相邻阶段的连线。

人工检查：

- 每个目标字段都能追溯到 edge、常量、待补映射或明确有损边界。
- 示例事件类型全部能选中对应 mapping group。
- start/end 使用同一配对键生成 scope 身份。
- 折叠前后映射语义一致；聚合连线计数等于其覆盖的规则数。
- 悬停字段只改变视觉焦点，不改变场景筛选结果。
- 字段侧栏的“直接”仅表示一步 edge；最终 Target 沿出边递归并且只取 kind=target 的字段；Source 只取 kind=source 的上游字段。
- 规则颜色在 Light/Dark 下都可区分，图例线宽与图中线宽一致可辨。
- 显式 `table` 的 stage 归属与字段 stage 一致；同一 table 内的字段可独立折叠。
- 缩放、平移、调整表间距后，SVG 端点必须仍从具体字段或折叠表头出发，不允许视觉错位。
- 所有 `fallback` 都写清优先级。
- 未在样例出现的映射分支显式标注 `Unobserved`，不要用“通过”冒充验证。

