# Hippocampus

**6-layer persistent memory for AI coding assistants.**

Hippocampus gives OpenCode, Claude Code, Cursor, and other AI assistants true long-term memory. It silently remembers every decision, bug fix, and architecture choice across all your sessions — and surfaces the exact right context exactly when the AI needs it.

## The 6 Layers

| Layer | What It Does |
|-------|-------------|
| **1. SQLite + FTS5** | Full-text search across all indexed content |
| **2. Vector Embeddings** | Semantic search via OpenAI `text-embedding-3-small` |
| **3. Graph Relations** | Connections between related chunks (brand coherence, voice references) |
| **4. Decay/Pruning** | Stale content fades over time (72h decay, 30-day prune) |
| **5. Dream Cycle** | Runs on compaction to consolidate memories, build edges, track untracked chunks |
| **6. Context Injection** | Auto-searches memory on every user message, injects relevant context |

## Features

- **Local-first** — SQLite database, no external services required
- **Brand-aware** — Chunk classification by brand, type, and priority
- **Hot-Cold Prioritization** — Recent and frequently accessed memories surface first
- **Migration Script** — One-shot indexer that pulls from OpenClaw, Kimaki, and brand voice files
- **OpenCode Plugin** — Drop-in plugin for `opencode.json`

## Installation

```bash
git clone https://github.com/jairodriguez/hippocampus.git
cd hippocampus
npm install
npm run build
```

## Usage

### As an OpenCode Plugin

Add to your `opencode.json`:

```json
{
  "plugin": [
    "./.opencode/plugin/memory-system/dist/index.js"
  ]
}
```

### Migration

Populate the memory system from existing sources:

```bash
python3 scripts/migrate-memory.py --dry-run    # preview what would be indexed
python3 scripts/migrate-memory.py              # run the migration
python3 scripts/migrate-memory.py --verbose    # see every chunk
```

### Memory Tools (available to the AI)

- `memory_search` — Search project memory for prior work, decisions, dates, people
- `memory_get` — Read specific sections from memory files
- `memory_write` — Save important learnings to memory
- `memory_dream` — Run the Dream Cycle: decay, prune, build graph edges

## Architecture

```
memory/
├── memory.sqlite          # Main database (FTS5 + vectors + graph)
└── YYYY-MM-DD.md          # Daily logs (optional)

.opencode/
└── plugin/
    └── memory-system/
        ├── index.ts       # Main plugin (683 lines)
        ├── dist/
        │   └── index.js   # Compiled output
        └── scripts/
            └── migrate-memory.py  # One-shot migration script
```

## Configuration

The plugin looks for these files in your project root:
- `SOUL.md` — Personality and principles
- `IDENTITY.md` — Role definition
- `MEMORY.md` — Curated long-term memory
- `memory/YYYY-MM-DD.md` — Daily logs

## How It Works

1. **On startup** — Loads SOUL.md, IDENTITY.md, MEMORY.md into the system prompt
2. **On every user message** — Runs semantic search, injects relevant context
3. **On compaction** — Runs the Dream Cycle (decay stale memories, prune dead chunks, build graph edges)
4. **On memory_write** — Indexes new content, updates FTS, initializes decay

## Migration Sources

The migration script supports:
- **OpenClaw SQLite** — `~/.openclaw/memory/*.sqlite`
- **Kimaki memory files** — `memory/*.md` daily logs
- **Brand voice files** — `brands/{brand}/content/00-assets/voice-guide.md`
- **Custom sources** — Add to `BRAND_VOICE_FILES` in the script

## Relevance Filtering

The migration script filters for content relevant to the agent's domain:
- Content generation, brand management, newsletter operations
- Excludes: supplier contracts, accounting, animal records, config management

## License

MIT
