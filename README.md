# aihes/skills

Personal collection of reusable, battle-tested **Agent Skills** for Claude Code, Codex, Antigravity, Cursor, and any agent supporting the open `SKILL.md` standard.

> Every skill in this repository is distilled from real production workflows—complete with working scripts, verified parameter defaults, and hard-won failure modes so agents skip trial-and-error.

## Available Skills

| Skill | Category | What It Does | Companion Write-up |
|---|---|---|---|
| [`ai-song-parody-mv`](./skills/ai-song-parody-mv/SKILL.md) | Audio / Music / Video | Preserve an original song's exact melody & studio backing track, rewrite lyrics (Mandarin + English, from pop-rap to high-vibrato classical ballads) or do fast-path original-lyrics voice covers with your own timbre (`HTDemucs` + `ROSVOT` + `SoulX-Singer` + `Seed-VC` 44.1kHz + vocal-pocket mix), and package into a photorealistic real-motion Image-to-Video MV with high-contrast slanted calligraphy subtitles. | [中文实战](https://signal.aihes.dev/articles/ai-parody-song-mv-soulx-seedvc/) · [English Deep Dive](https://signal.aihes.dev/en/articles/ai-parody-song-mv-soulx-seedvc/) |
| [`miaoshou-erp`](./skills/miaoshou-erp/SKILL.md) | E-Commerce / ERP | Zero-dependency Python 3 CLI wrapping Miaoshou ERP's official Streamable HTTP MCP gateway (`https://j.erp.91miaoshou.com/mcp`) with no MCP server setup required—covers all 56 tool groups, read-only shortcuts for Ozon shops/packages/profit/sales/collect-box, 1688 resell accounts, purchase records & warehouses, automatic secret redaction, and a fail-safe `--confirm-write` guardrail for all write/shipping/waybill/purchasing/publishing calls. | [56-Group Catalog](./skills/miaoshou-erp/references/tool-groups.md) |
| [`wechat-article-writer`](./skills/wechat-article-writer/SKILL.md) | Writing / Content Ops | Anti-AI-smell long-form & WeChat Official Account (「AI贺贺」) writing collaboration skill with human-in-the-loop annotation feedback (`references/owner-annotations.md`), deterministic Python linter (`scripts/check_ai_smell.py` covering full-text prose across `---` dividers while skipping fenced code blocks, blocking packaging buzzwords & unrendered image placeholders), short human titles, embedded `@2x` diagrams, and WeChat HTML anti-garble templates (`references/wechat-html-and-assets.md`). | [Owner Annotations](./skills/wechat-article-writer/references/owner-annotations.md) · [WeChat HTML & Assets](./skills/wechat-article-writer/references/wechat-html-and-assets.md) |

## Quick Install

### Option 1: One-line install with Skills CLI (recommended)

```bash
npx skills add aihes/skills
```

Install a single skill:

```bash
npx skills add aihes/skills --skill ai-song-parody-mv
```

### Option 2: Clone and symlink locally

```bash
git clone https://github.com/aihes/skills.git
cd skills
./install.sh
```

By default, `./install.sh` symlinks every folder under `skills/` into `~/.agents/skills/`. Use flags to customize:

```bash
./install.sh --dry-run                          # Preview symlinks without modifying disk
./install.sh --skill ai-song-parody-mv          # Install only one skill
./install.sh --target ~/.claude/skills          # Install into Claude Code's skill directory
./install.sh --target ~/.codex/skills           # Install into Codex's skill directory
```

## Repository Layout

```text
aihes/skills/
├── README.md
├── LICENSE
├── install.sh
└── skills/
    └── <skill-name>/
        ├── SKILL.md          # Trigger metadata + lean procedural workflow
        ├── scripts/          # Deterministic, parameterized helper scripts
        └── references/       # Deep setup guides, pitfall tables, schemas
```

## Conventions for Adding New Skills

1. Place each skill under `skills/<kebab-case-name>/` with a required `SKILL.md` (`name` + `description` YAML frontmatter).
2. Keep `SKILL.md` concise and procedural; move verbose setup instructions and benchmark tables into `references/`.
3. Never commit secrets, personal file paths, or large binary weights/media files to this repository.

## License

MIT — see [LICENSE](./LICENSE).
