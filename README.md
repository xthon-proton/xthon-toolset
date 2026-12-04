# xthon-toolset

自定义 agent skills 集合，遵循 [Agent Skills](https://agentskills.io) 规范，可通过 [`npx skills`](https://github.com/vercel-labs/skills) 安装与更新。

## Skills

| Skill | 用途 |
| --- | --- |
| `visual-diagrams` | 用统一视觉 token 绘制架构图、数据流图、瀑布轨迹图、事件模型、ER 图、时间线、对比矩阵 |
| `sql-to-er-diagram` | 从 SQL DDL、Prisma、DBML、Mermaid、PlantUML 或 ORM schema 生成离线 ERD SVG |
| `field-mapping-diagram` | 从 JSON、JSON Schema、DDL 或转换契约生成字段级映射/血缘图（交互式自包含 HTML） |

## 安装

需要 Node.js 22.20 或更高版本。

项目级安装（默认，安装到当前项目；选择多个 agent 时写入 `.agents/skills/` 并链接到各 agent 目录）：

```bash
npx skills add xthon-proton/xthon-toolset
```

一次安装全部 skill 到所有检测到的 agent：

```bash
npx skills add xthon-proton/xthon-toolset --all
```

安装到用户级目录（所有项目可用）：

```bash
npx skills add xthon-proton/xthon-toolset -g
```

只安装指定 skill：

```bash
npx skills add xthon-proton/xthon-toolset --skill field-mapping-diagram
```

## 更新

```bash
npx skills update
```

只更新本仓库的 skill：

```bash
npx skills update visual-diagrams sql-to-er-diagram field-mapping-diagram
```

项目级安装会生成 `skills-lock.json`，应提交到使用方的仓库；其他机器或 CI 用 `npx skills install` 还原。

## 目录结构

```text
skills/
├── visual-diagrams/
│   └── SKILL.md
├── sql-to-er-diagram/
│   ├── SKILL.md
│   └── scripts/
│       ├── install-renderer.sh
│       └── render-erd.sh
└── field-mapping-diagram/
    ├── SKILL.md
    └── scripts/
        └── render_mapping.py
```

新增 skill：创建 `skills/<name>/SKILL.md`，frontmatter 至少包含 `name` 和 `description`。

## 运行依赖

- `sql-to-er-diagram`：`bash`；首次安装 renderer 时需要 `npm`。渲染本身不联网。
- `field-mapping-diagram`：`python3`（只用标准库）。

## 隐私

三个 skill 都只处理本地文件，不上传 schema、字段或样例数据，不依赖托管绘图网站。
