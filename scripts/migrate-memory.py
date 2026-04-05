#!/usr/bin/env python3
"""
Newsletter Orchestrator Memory Migration Script
================================================
Migrates memory from OpenClaw and Kimaki sources into the
6-layer Hippocampus memory system for the newsletter project.

Filters for relevance: only indexes content related to
content generation, brand management, and newsletter operations.

Usage:
    cd /Users/Shared/clawd/newsletter
    .opencode/plugin/memory-system/scripts/migrate-memory.py [--dry-run] [--verbose]
"""

import sqlite3
import os
import sys
import json
import hashlib
import time
import re
from pathlib import Path
from datetime import datetime, timezone

# ─── Configuration ───────────────────────────────────────────────────────────

PROJECT_DIR = Path("/Users/Shared/clawd/newsletter")
HIPPOCAMPUS_DB = PROJECT_DIR / "memory" / "memory.sqlite"

# OpenClaw memory sources
# Order matters: earlier sources take priority for deduplication
OPENCLAW_DIR = Path("/Users/clawdbot/.openclaw/memory")
OPENCLAW_SOURCES = {
    "aiwithjai-ceo": {
        "path": OPENCLAW_DIR / "aiwithjai-ceo.sqlite",
        "brand": "ai.withjai",
        "type": "brand-identity",
        "priority": "critical",
        "description": "AIwithJai brand identity, voice, feedback, content pillars"
    },
    "chief-of-staff": {
        "path": OPENCLAW_DIR / "chief-of-staff.sqlite",
        "brand": "all",
        "type": "operations",
        "priority": "high",
        "description": "System architecture, marketing stacks, operational learnings"
    },
    "main": {
        "path": OPENCLAW_DIR / "main.sqlite",
        "brand": "all",
        "type": "daily-logs",
        "priority": "high",
        "description": "Daily logs, session summaries, cross-project context (deduped against chief-of-staff)"
    },
}

# Track which paths have been indexed to avoid duplication across sources
_indexed_paths = set()

# Track which paths have been indexed to avoid duplication across sources
_indexed_paths = set()

# Kimaki memory source
KIMAKI_MEMORY_DIR = Path("/Users/clawdbot/clawd/memory")

# Brand voice files already in the project
BRAND_VOICE_FILES = [
    {
        "path": "brands/ai.withjai/content/00-assets/voice-guide.md",
        "brand": "ai.withjai",
        "type": "voice-guide",
        "priority": "critical",
        "description": "Full brand voice guide for ai.withjai"
    },
    {
        "path": "brands/ai.withjai/content/00-assets/voice-dna.md",
        "brand": "ai.withjai",
        "type": "voice-dna",
        "priority": "critical",
        "description": "Voice DNA extracted from 3 years of journaling"
    },
    {
        "path": "brands/ai.withjai/content/00-assets/brand-voice/voice-dna.json",
        "brand": "ai.withjai",
        "type": "voice-dna-structured",
        "priority": "critical",
        "description": "Structured voice DNA JSON with patterns and validation"
    },
    {
        "path": "global-assets/voice/twitter-voice-patterns.md",
        "brand": "all",
        "type": "voice-patterns",
        "priority": "high",
        "description": "Twitter voice patterns from published threads"
    },
    {
        "path": "global-assets/brand-voice/philosophy.md",
        "brand": "all",
        "type": "content-philosophy",
        "priority": "medium",
        "description": "Editorial mindset and context engineering philosophy"
    },
    {
        "path": "brands/enchantents/content/00-assets/voice-guide.md",
        "brand": "enchantents",
        "type": "voice-guide",
        "priority": "high",
        "description": "Enchantents brand voice guide"
    },
    {
        "path": "brands/xelite.one/content/00-assets/voice-guide.md",
        "brand": "xelite.one",
        "type": "voice-guide",
        "priority": "high",
        "description": "XElite brand voice guide"
    },
    {
        "path": "brands/voxcoach.online/content/00-assets/voice-guide.md",
        "brand": "voxcoach.online",
        "type": "voice-guide",
        "priority": "high",
        "description": "VoxCoach brand voice guide"
    },
    {
        "path": "brands/health.withjai/content/00-assets/voice-guide.md",
        "brand": "health.withjai",
        "type": "voice-guide",
        "priority": "high",
        "description": "Health.withJai brand voice guide"
    },
    {
        "path": "brands/enchantents/content/00-assets/voice-guide.md",
        "brand": "enchantents",
        "type": "voice-guide",
        "priority": "high",
        "description": "Enchantents brand voice guide"
    },
    {
        "path": "brands/linkedgraphix/content/00-assets/voice-guide.md",
        "brand": "linkedgraphix",
        "type": "voice-guide",
        "priority": "high",
        "description": "LinkedGraphix brand voice guide"
    },
    {
        "path": "brands/enchantents/content/00-assets/voice-guide.md",
        "brand": "enchantents",
        "type": "voice-guide",
        "priority": "high",
        "description": "Enchantents brand voice guide"
    },
    {
        "path": "brands/linkedgraphix/content/00-assets/voice-guide.md",
        "brand": "linkedgraphix",
        "type": "voice-guide",
        "priority": "high",
        "description": "LinkedGraphix brand voice guide"
    },
]

# Relevance filter keywords
# Chunks must contain at least one of these to be indexed
RELEVANCE_KEYWORDS = [
    # Content generation
    "newsletter", "content", "blog", "article", "post", "thread", "tweet",
    "draft", "publish", "editorial", "copy", "writing", "voice", "tone",
    "brand", "story", "hook", "headline", "outline", "SEO", "AEO",
    
    # Brand management
    "ai.withjai", "aiwithjai", "enchantents", "xelite", "voxcoach",
    "health.withjai", "linkedgraphix", "withjai", "nomadixgear",
    "madamgroovy", "natureshares", "tektiqua", "vibecode",
    
    # Production pipeline
    "pipeline", "workflow", "production", "phase", "research",
    "curate", "iterate", "refine", "quality", "gate", "review",
    "notebooklm", "remotion", "wordpress", "playwright",
    
    # Social media
    "twitter", "instagram", "linkedin", "tiktok", "social",
    "engagement", "follower", "analytics", "metric", "performance",
    "open rate", "click rate", "conversion",
    
    # AI/Tools
    "claude", "gemini", "gpt", "AI agent", "automation", "prompt",
    "context", "embedding", "memory", "vector", "RAG",
    
    # Business operations (content-related)
    "marketing", "growth", "audience", "lead", "funnel",
    "monetization", "revenue", "product", "kit", "bundle",
    "launch", "campaign", "strategy",
    
    # Farm-to-founder (brand identity)
    "farm", "goat", "volcano", "coffee", "freedom",
    "digital leverage", "robotic drama", "slow is fast",
    "buy back", "cloud forest", "conservation",
]

# Exclusion patterns - skip chunks that are ONLY about these
EXCLUSION_PATTERNS = [
    r"nomadixgear.*(supplier|contract|bodega|inventory|shipping)",
    r"zoho.*(book|receipt|invoice|accounting)",
    r"teyoapa.*(animal|embarazo|ficha|bitacora|galera)",
    r"config.*(binding|agent.*create|agent.*update|multi-agent)",
    r"cron.*(heartbeat|keep.alive|watchdog)",
    r"stripe.*(checkout|payment|subscription).*api",
    r"paperclip.*api",
    r"ssh.*server",
    r"database.*(migration|schema|backup)",
]

# ─── Hippocampus Database Schema ─────────────────────────────────────────────

def init_hippocampus_db(db_path: Path) -> sqlite3.Connection:
    """Initialize or connect to the Hippocampus SQLite database."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    
    # Create tables if they don't exist
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        
        CREATE TABLE IF NOT EXISTS files (
            path TEXT PRIMARY KEY,
            last_indexed REAL,
            chunk_count INTEGER DEFAULT 0
        );
        
        CREATE TABLE IF NOT EXISTS chunks (
            id TEXT PRIMARY KEY,
            path TEXT NOT NULL,
            start_line INTEGER,
            end_line INTEGER,
            text TEXT,
            source TEXT,
            created_at REAL DEFAULT (strftime('%s', 'now')),
            access_count INTEGER DEFAULT 0,
            last_accessed REAL,
            FOREIGN KEY (path) REFERENCES files(path)
        );
        
        CREATE TABLE IF NOT EXISTS chunks_fts (
            id TEXT PRIMARY KEY,
            text TEXT
        );
        
        CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts_content 
            USING fts5(id, text, content=chunks_fts, content_rowid=rowid);
        
        CREATE TABLE IF NOT EXISTS embedding_cache (
            text_hash TEXT PRIMARY KEY,
            embedding BLOB,
            created_at REAL DEFAULT (strftime('%s', 'now'))
        );
        
        CREATE TABLE IF NOT EXISTS memory_decay (
            chunk_id TEXT PRIMARY KEY,
            score REAL DEFAULT 1.0,
            last_accessed REAL,
            decay_rate REAL DEFAULT 0.001,
            FOREIGN KEY (chunk_id) REFERENCES chunks(id)
        );
        
        CREATE TABLE IF NOT EXISTS memory_relations (
            id TEXT PRIMARY KEY,
            source_id TEXT NOT NULL,
            target_id TEXT NOT NULL,
            relation_type TEXT,
            weight REAL DEFAULT 1.0,
            created_at REAL DEFAULT (strftime('%s', 'now')),
            FOREIGN KEY (source_id) REFERENCES chunks(id),
            FOREIGN KEY (target_id) REFERENCES chunks(id)
        );
    """)
    
    # Add brand/type/priority/description columns if they don't exist (migration from old schema)
    for col, default in [("brand", "'all'"), ("type", "'general'"), ("priority", "'medium'"), ("description", "''")]:
        try:
            conn.execute(f"ALTER TABLE chunks ADD COLUMN {col} TEXT DEFAULT {default}")
        except sqlite3.OperationalError:
            pass  # Column already exists
    
    conn.commit()
    return conn


def chunk_exists(conn: sqlite3.Connection, chunk_id: str) -> bool:
    """Check if a chunk already exists in the database."""
    result = conn.execute("SELECT 1 FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
    return result is not None


def insert_chunk(conn: sqlite3.Connection, chunk_id: str, path: str, 
                 start_line: int, end_line: int, text: str, source: str,
                 brand: str = "all", chunk_type: str = "general",
                 priority: str = "medium", description: str = ""):
    """Insert a chunk into the database."""
    conn.execute("""
        INSERT OR REPLACE INTO chunks 
        (id, path, start_line, end_line, text, source, brand, type, priority, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (chunk_id, path, start_line, end_line, text, source, brand, 
          chunk_type, priority, description))
    
    # Update FTS
    conn.execute("INSERT OR REPLACE INTO chunks_fts (id, text) VALUES (?, ?)",
                 (chunk_id, text))
    
    # Initialize decay
    conn.execute("""
        INSERT OR IGNORE INTO memory_decay (chunk_id, score, last_accessed)
        VALUES (?, 1.0, strftime('%s', 'now'))
    """, (chunk_id,))
    
    # Update file tracking
    conn.execute("""
        INSERT OR REPLACE INTO files (path, last_indexed, chunk_count)
        VALUES (?, strftime('%s', 'now'), 
                COALESCE((SELECT chunk_count FROM files WHERE path = ?), 0) + 1)
    """, (path, path))


def generate_chunk_id(path: str, start_line: int, end_line: int, text: str) -> str:
    """Generate a deterministic chunk ID."""
    content = f"{path}:{start_line}-{end_line}:{text[:100]}"
    return hashlib.sha256(content.encode()).hexdigest()[:16]


# ─── Relevance Filtering ─────────────────────────────────────────────────────

def is_relevant(text: str, path: str) -> bool:
    """Check if a chunk is relevant to the newsletter orchestrator."""
    text_lower = text.lower()
    path_lower = path.lower()
    combined = f"{text_lower} {path_lower}"
    
    # Check exclusion patterns first
    for pattern in EXCLUSION_PATTERNS:
        if re.search(pattern, combined, re.IGNORECASE):
            # But allow if it also has strong relevance signals
            strong_signals = ["newsletter", "content", "brand voice", "ai.withjai", 
                            "marketing", "social", "twitter", "instagram"]
            has_strong = any(s in combined for s in strong_signals)
            if not has_strong:
                return False
    
    # Check for relevance keywords
    keyword_count = sum(1 for kw in RELEVANCE_KEYWORDS if kw.lower() in combined)
    return keyword_count >= 1


def classify_chunk(text: str, path: str, source: str) -> tuple[str, str, str]:
    """Classify a chunk into brand, type, and priority."""
    text_lower = text.lower()
    path_lower = path.lower()
    combined = f"{text_lower} {path_lower}"
    
    # Determine brand
    brand = "all"
    if "ai.withjai" in combined or "aiwithjai" in combined:
        brand = "ai.withjai"
    elif "enchantents" in combined:
        brand = "enchantents"
    elif "xelite" in combined:
        brand = "xelite.one"
    elif "voxcoach" in combined:
        brand = "voxcoach.online"
    elif "health.withjai" in combined:
        brand = "health.withjai"
    elif "linkedgraphix" in combined:
        brand = "linkedgraphix"
    
    # Determine type
    chunk_type = "general"
    if any(kw in combined for kw in ["voice", "tone", "dna", "style guide", "brand voice"]):
        chunk_type = "voice"
    elif any(kw in combined for kw in ["newsletter", "content pillar", "structure"]):
        chunk_type = "content-strategy"
    elif any(kw in combined for kw in ["workflow", "pipeline", "production", "phase"]):
        chunk_type = "workflow"
    elif any(kw in combined for kw in ["twitter", "tweet", "thread", "x/", "social"]):
        chunk_type = "social"
    elif any(kw in combined for kw in ["metric", "performance", "open rate", "click rate"]):
        chunk_type = "metrics"
    elif any(kw in combined for kw in ["marketing", "growth", "funnel", "lead"]):
        chunk_type = "marketing"
    elif any(kw in combined for kw in ["error", "fail", "bug", "issue", "broken"]):
        chunk_type = "error-log"
    elif any(kw in combined for kw in ["lesson", "learned", "insight", "tip"]):
        chunk_type = "learning"
    elif "daily" in path_lower or re.match(r"\d{4}-\d{2}-\d{2}", path_lower):
        chunk_type = "daily-log"
    
    # Determine priority
    priority = "medium"
    if any(kw in combined for kw in ["forbidden", "never use", "avoid", "do not"]):
        priority = "critical"
    elif any(kw in combined for kw in ["voice guide", "voice dna", "brand identity", 
                                        "content pillar", "performance target"]):
        priority = "high"
    elif chunk_type in ["voice", "content-strategy", "workflow"]:
        priority = "high"
    
    return brand, chunk_type, priority


# ─── Source Readers ──────────────────────────────────────────────────────────

def read_openclaw_sqlite(conn: sqlite3.Connection, source_name: str, 
                         source_config: dict, dry_run: bool = False,
                         verbose: bool = False) -> dict:
    """Read chunks from an OpenClaw SQLite database."""
    global _indexed_paths
    
    db_path = source_config["path"]
    if not db_path.exists():
        print(f"  ⚠️  Source not found: {db_path}")
        return {"indexed": 0, "skipped": 0, "errors": 0}
    
    try:
        src_conn = sqlite3.connect(str(db_path))
        chunks = src_conn.execute("""
            SELECT path, start_line, end_line, text 
            FROM chunks 
            ORDER BY path, start_line
        """).fetchall()
        src_conn.close()
    except Exception as e:
        print(f"  ❌ Error reading {db_path}: {e}")
        return {"indexed": 0, "skipped": 0, "errors": 1}
    
    stats = {"indexed": 0, "skipped": 0, "errors": 0}
    
    for path, start_line, end_line, text in chunks:
        if not text or not text.strip():
            stats["skipped"] += 1
            continue
        
        # Cross-source deduplication: skip if same path was already indexed
        # from an earlier source (aiwithjai-ceo > chief-of-staff > main)
        dedup_key = f"{path}:{start_line}-{end_line}"
        if dedup_key in _indexed_paths:
            stats["skipped"] += 1
            continue
        
        if not is_relevant(text, path):
            stats["skipped"] += 1
            continue
        
        chunk_id = generate_chunk_id(path, start_line, end_line, text)
        
        if chunk_exists(conn, chunk_id):
            stats["skipped"] += 1
            continue
        
        _indexed_paths.add(dedup_key)
        
        brand, chunk_type, priority = classify_chunk(text, path, source_name)
        
        if dry_run:
            if verbose:
                print(f"    [DRY RUN] Would index: {path}:{start_line}-{end_line} "
                      f"[{brand}/{chunk_type}/{priority}]")
            stats["indexed"] += 1
            continue
        
        try:
            insert_chunk(conn, chunk_id, path, start_line, end_line, text,
                        source_name, brand, chunk_type, priority,
                        source_config.get("description", ""))
            stats["indexed"] += 1
            if verbose:
                print(f"    ✅ Indexed: {path}:{start_line}-{end_line} "
                      f"[{brand}/{chunk_type}/{priority}]")
        except Exception as e:
            print(f"    ❌ Error indexing {path}:{start_line}-{end_line}: {e}")
            stats["errors"] += 1
    
    return stats


def read_kimaki_memory(conn: sqlite3.Connection, memory_dir: Path,
                       dry_run: bool = False, verbose: bool = False) -> dict:
    """Read Kimaki memory markdown files."""
    if not memory_dir.exists():
        print(f"  ⚠️  Kimaki memory dir not found: {memory_dir}")
        return {"indexed": 0, "skipped": 0, "errors": 0}
    
    stats = {"indexed": 0, "skipped": 0, "errors": 0}
    
    for md_file in sorted(memory_dir.glob("*.md")):
        if md_file.name.startswith("."):
            continue
        
        try:
            text = md_file.read_text()
        except Exception as e:
            print(f"  ❌ Error reading {md_file}: {e}")
            stats["errors"] += 1
            continue
        
        if not is_relevant(text, str(md_file)):
            stats["skipped"] += 1
            continue
        
        # Split into chunks of ~80 lines
        lines = text.split("\n")
        chunk_size = 80
        
        for i in range(0, len(lines), chunk_size):
            chunk_lines = lines[i:i + chunk_size]
            chunk_text = "\n".join(chunk_lines)
            
            if not chunk_text.strip():
                stats["skipped"] += 1
                continue
            
            rel_path = f"kimaki/memory/{md_file.name}"
            start_line = i + 1
            end_line = min(i + chunk_size, len(lines))
            chunk_id = generate_chunk_id(rel_path, start_line, end_line, chunk_text)
            
            if chunk_exists(conn, chunk_id):
                stats["skipped"] += 1
                continue
            
            brand, chunk_type, priority = classify_chunk(chunk_text, rel_path, "kimaki")
            
            if dry_run:
                if verbose:
                    print(f"    [DRY RUN] Would index: {rel_path}:{start_line}-{end_line} "
                          f"[{brand}/{chunk_type}/{priority}]")
                stats["indexed"] += 1
                continue
            
            try:
                insert_chunk(conn, chunk_id, rel_path, start_line, end_line, chunk_text,
                            "kimaki", brand, chunk_type, priority,
                            f"Kimaki memory: {md_file.name}")
                stats["indexed"] += 1
                if verbose:
                    print(f"    ✅ Indexed: {rel_path}:{start_line}-{end_line} "
                          f"[{brand}/{chunk_type}/{priority}]")
            except Exception as e:
                print(f"    ❌ Error indexing {rel_path}: {e}")
                stats["errors"] += 1
    
    return stats


def read_brand_voice_files(conn: sqlite3.Connection, files: list,
                           project_dir: Path, dry_run: bool = False,
                           verbose: bool = False) -> dict:
    """Read brand voice files from the project."""
    stats = {"indexed": 0, "skipped": 0, "errors": 0}
    
    for file_config in files:
        file_path = project_dir / file_config["path"]
        if not file_path.exists():
            print(f"  ⚠️  Voice file not found: {file_path}")
            stats["skipped"] += 1
            continue
        
        try:
            text = file_path.read_text()
        except Exception as e:
            print(f"  ❌ Error reading {file_path}: {e}")
            stats["errors"] += 1
            continue
        
        # Split into chunks
        lines = text.split("\n")
        chunk_size = 80
        
        for i in range(0, len(lines), chunk_size):
            chunk_lines = lines[i:i + chunk_size]
            chunk_text = "\n".join(chunk_lines)
            
            if not chunk_text.strip():
                stats["skipped"] += 1
                continue
            
            rel_path = file_config["path"]
            start_line = i + 1
            end_line = min(i + chunk_size, len(lines))
            chunk_id = generate_chunk_id(rel_path, start_line, end_line, chunk_text)
            
            if chunk_exists(conn, chunk_id):
                stats["skipped"] += 1
                continue
            
            if dry_run:
                if verbose:
                    print(f"    [DRY RUN] Would index: {rel_path}:{start_line}-{end_line} "
                          f"[{file_config['brand']}/{file_config['type']}/{file_config['priority']}]")
                stats["indexed"] += 1
                continue
            
            try:
                insert_chunk(conn, chunk_id, rel_path, start_line, end_line, chunk_text,
                            "brand-voice", file_config["brand"], file_config["type"],
                            file_config["priority"], file_config["description"])
                stats["indexed"] += 1
                if verbose:
                    print(f"    ✅ Indexed: {rel_path}:{start_line}-{end_line} "
                          f"[{file_config['brand']}/{file_config['type']}]")
            except Exception as e:
                print(f"    ❌ Error indexing {rel_path}: {e}")
                stats["errors"] += 1
    
    return stats


# ─── Graph Relations ─────────────────────────────────────────────────────────

def build_graph_relations(conn: sqlite3.Connection, verbose: bool = False):
    """Build semantic relations between chunks."""
    print("\n  🔗 Building graph relations...")
    
    # Get all chunks
    chunks = conn.execute("SELECT id, path, brand, type, text FROM chunks").fetchall()
    
    # Build index by brand and type
    by_brand = {}
    by_type = {}
    for chunk_id, path, brand, chunk_type, text in chunks:
        by_brand.setdefault(brand, []).append((chunk_id, path, text))
        by_type.setdefault(chunk_type, []).append((chunk_id, path, text))
    
    relations_created = 0
    
    # Connect chunks within the same brand
    for brand, brand_chunks in by_brand.items():
        if len(brand_chunks) < 2:
            continue
        
        for i in range(len(brand_chunks)):
            for j in range(i + 1, len(brand_chunks)):
                id1, path1, text1 = brand_chunks[i]
                id2, path2, text2 = brand_chunks[j]
                
                # Check if they share keywords
                words1 = set(text1.lower().split())
                words2 = set(text2.lower().split())
                overlap = len(words1 & words2)
                
                if overlap > 5:  # Significant overlap
                    relation_id = hashlib.sha256(
                        f"brand:{id1}:{id2}".encode()
                    ).hexdigest()[:16]
                    
                    try:
                        conn.execute("""
                            INSERT OR REPLACE INTO memory_relations 
                            (id, source_id, target_id, relation_type, weight)
                            VALUES (?, ?, ?, 'brand-coherence', ?)
                        """, (relation_id, id1, id2, min(overlap / 20, 1.0)))
                        relations_created += 1
                    except Exception:
                        pass
    
    # Connect voice files to their brand's content
    voice_chunks = by_type.get("voice", []) + by_type.get("voice-dna", []) + \
                   by_type.get("voice-guide", []) + by_type.get("voice-dna-structured", [])
    
    for voice_id, voice_path, voice_text in voice_chunks:
        # Find chunks of the same brand
        brand = voice_path.split("/")[0] if "/" in voice_path else "all"
        brand_chunks = by_brand.get(brand, [])
        
        for chunk_id, chunk_path, chunk_text in brand_chunks:
            if chunk_id == voice_id:
                continue
            
            relation_id = hashlib.sha256(
                f"voice:{voice_id}:{chunk_id}".encode()
            ).hexdigest()[:16]
            
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO memory_relations 
                    (id, source_id, target_id, relation_type, weight)
                    VALUES (?, ?, ?, 'voice-reference', 0.8)
                """, (relation_id, voice_id, chunk_id))
                relations_created += 1
            except Exception:
                pass
    
    if verbose:
        print(f"    Created {relations_created} relations")
    else:
        print(f"    Created {relations_created} relations")


# ─── Main Migration ──────────────────────────────────────────────────────────

def main():
    dry_run = "--dry-run" in sys.argv
    verbose = "--verbose" in sys.argv
    
    print("=" * 60)
    print("Newsletter Orchestrator Memory Migration")
    print("=" * 60)
    print(f"Project: {PROJECT_DIR}")
    print(f"Database: {HIPPOCAMPUS_DB}")
    print(f"Mode: {'DRY RUN' if dry_run else 'LIVE'}")
    print()
    
    # Initialize database
    conn = init_hippocampus_db(HIPPOCAMPUS_DB)
    
    # Record migration start
    migration_id = f"migration-{datetime.now(timezone.utc).strftime('%Y-%m-%d-%H%M')}"
    conn.execute("""
        INSERT OR REPLACE INTO meta (key, value) 
        VALUES (?, ?)
    """, ("last_migration", migration_id))
    conn.execute("""
        INSERT OR REPLACE INTO meta (key, value) 
        VALUES (?, ?)
    """, ("migration_started", str(time.time())))
    conn.commit()
    
    total_stats = {"indexed": 0, "skipped": 0, "errors": 0}
    
    # Phase 1: OpenClaw memory sources
    print("📦 Phase 1: OpenClaw Memory Sources")
    for source_name, source_config in OPENCLAW_SOURCES.items():
        print(f"\n  📂 {source_name} ({source_config['description']})")
        stats = read_openclaw_sqlite(conn, source_name, source_config, dry_run, verbose)
        total_stats["indexed"] += stats["indexed"]
        total_stats["skipped"] += stats["skipped"]
        total_stats["errors"] += stats["errors"]
        print(f"  → {stats['indexed']} indexed, {stats['skipped']} skipped, {stats['errors']} errors")
    
    # Phase 2: Kimaki memory files
    print("\n📦 Phase 2: Kimaki Memory Files")
    stats = read_kimaki_memory(conn, KIMAKI_MEMORY_DIR, dry_run, verbose)
    total_stats["indexed"] += stats["indexed"]
    total_stats["skipped"] += stats["skipped"]
    total_stats["errors"] += stats["errors"]
    print(f"  → {stats['indexed']} indexed, {stats['skipped']} skipped, {stats['errors']} errors")
    
    # Phase 3: Brand voice files
    print("\n📦 Phase 3: Brand Voice Files")
    stats = read_brand_voice_files(conn, BRAND_VOICE_FILES, PROJECT_DIR, dry_run, verbose)
    total_stats["indexed"] += stats["indexed"]
    total_stats["skipped"] += stats["skipped"]
    total_stats["errors"] += stats["errors"]
    print(f"  → {stats['indexed']} indexed, {stats['skipped']} skipped, {stats['errors']} errors")
    
    # Phase 4: Build graph relations
    if not dry_run:
        build_graph_relations(conn, verbose)
    
    # Record migration complete
    if not dry_run:
        conn.execute("""
            INSERT OR REPLACE INTO meta (key, value) 
            VALUES (?, ?)
        """, ("migration_completed", str(time.time())))
        conn.execute("""
            INSERT OR REPLACE INTO meta (key, value) 
            VALUES (?, ?)
        """, ("total_chunks", str(conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])))
        conn.commit()
    
    # Summary
    print("\n" + "=" * 60)
    print("Migration Summary")
    print("=" * 60)
    print(f"  ✅ Indexed:  {total_stats['indexed']}")
    print(f"  ⏭️  Skipped:  {total_stats['skipped']}")
    print(f"  ❌ Errors:   {total_stats['errors']}")
    
    if not dry_run:
        # Show breakdown by brand
        print("\n  Chunks by brand:")
        for row in conn.execute("SELECT brand, COUNT(*) FROM chunks GROUP BY brand ORDER BY COUNT(*) DESC"):
            print(f"    {row[0]}: {row[1]}")
        
        # Show breakdown by type
        print("\n  Chunks by type:")
        for row in conn.execute("SELECT type, COUNT(*) FROM chunks GROUP BY type ORDER BY COUNT(*) DESC"):
            print(f"    {row[0]}: {row[1]}")
        
        # Show total relations
        rel_count = conn.execute("SELECT COUNT(*) FROM memory_relations").fetchone()[0]
        print(f"\n  🔗 Graph relations: {rel_count}")
    
    conn.close()
    
    if dry_run:
        print("\n  ⚠️  This was a dry run. No changes were made.")
        print("  Run without --dry-run to execute the migration.")
    
    print()


if __name__ == "__main__":
    main()
