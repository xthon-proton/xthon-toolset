---
name: sql-to-er-diagram
description: Generate local ERD SVG files from private SQL DDL, Prisma, DBML, Mermaid, PlantUML, TypeORM, Django, Sequelize, or SQLAlchemy schemas. Use only through the offline local CLI; never use public diagram websites, share links, browser storage, uploads, or external rendering services.
---

# SQL to ER Diagram

Generate ERDs entirely on this machine. Treat schemas, diagrams, table names, column names, relation names, output paths, and screenshots as confidential information.

## Mandatory privacy rules

- Never open `sqltoerdiagram.com`, another hosted diagram website, or a public web UI.
- Never use share/embed links, URL fragments, browser storage, cloud sync, image uploads, paste services, PR media, issue attachments, or third-party rendering/conversion services.
- Never send schema content or derived diagram data to a website, API, GitHub, chat attachment, analytics endpoint, or another machine.
- Never render in a browser. Use only the local CLI wrapper below.
- Never print schema or SVG contents in the response. Report only the local output path and concise parser warnings.
- Do not commit generated diagrams unless the user explicitly requests a repository-local output and has confirmed that the repository remains private.
- The rendering command must run with networking disabled. Tool installation is a separate, schema-free step.

## Generate an ERD

1. Install or refresh the renderer only once, without passing any schema or diagram data. Scripts live in `scripts/` next to this `SKILL.md`; set `skill_dir` to that directory (for example `.agents/skills/sql-to-er-diagram`, `.claude/skills/sql-to-er-diagram`, or the same paths under `$HOME`):

   ```bash
   skill_dir="<directory containing this SKILL.md>"
   "$skill_dir/scripts/install-renderer.sh"
   ```

2. Select the authoritative local schema. Prefer DDL containing explicit `PRIMARY KEY` and `FOREIGN KEY` constraints.
3. Render it through the offline wrapper:

   ```bash
   skill_dir="<directory containing this SKILL.md>"
   "$skill_dir/scripts/render-erd.sh" path/to/schema.sql
   ```

4. The default output is `diagrams/<schema-name>.erd.svg`. Override it with `ERD_OUTPUT`:

   ```bash
   ERD_OUTPUT=docs/database/orders.erd.svg \
     "$skill_dir/scripts/render-erd.sh" \
     schema/orders.sql --theme=light --direction=TB --spacing=spacious
   ```

5. Inspect the SVG locally with an installed editor or Preview. Do not upload a screenshot for viewing. Check table counts, PK/FK markers, relation directions, and missing references.
6. Return the output path and concise parse limitations. Do not include diagram contents.

The CLI accepts `--format`, `--tables`, `--theme=dark|light`, `--direction=LR|TB`, and `--spacing=compact|comfortable|spacious`. Auto-detection is preferred. The renderer is pinned to commit `49ca7d7d7d0dd6e0ad6d3f8ce4b73cb3369df40b`.

## Storage

- The CLI stores no project database or browser state.
- The input schema remains in its original local file.
- The generated SVG is a local file at `ERD_OUTPUT` or `diagrams/<schema-name>.erd.svg`.
- The wrapper creates the output directory and restricts the generated file to the current user (`0600` on Unix).
- The dedicated directory `~/.local/share/sql-to-er-diagram/renderer` contains renderer code only, never the schema.
- The actual rendering command executes the installed binary directly and does not invoke npm or npx.

## Suitability and limitations

This tool is suitable for physical/logical database ERDs: tables, columns, PK/UK/FK markers, crow's-foot cardinality, schema-qualified names, multiple SQL dialects, and ORM schema files.

It is not a general conceptual ER modeling tool. Expect these constraints:

- The local CLI produces an auto-laid-out SVG, not PNG, HTML, browser storage, or an editable project file.
- Relationships inferred from names such as `user_id` are heuristics. Prefer explicit foreign keys and review inferred links.
- Unsupported DDL clauses may not be represented in the diagram.
- Some complex DDL and ORM constructs are only partially parsed; report parser warnings instead of silently ignoring them.

Do not fall back to the hosted website when the local CLI fails. Diagnose the local input or renderer instead.
