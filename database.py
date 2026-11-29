import aiosqlite
from datetime import datetime
from typing import Optional, List, Dict, Any

DB_PATH = "storage.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                type TEXT NOT NULL,          -- link / note / code / other
                title TEXT,
                content TEXT NOT NULL,
                tags TEXT DEFAULT '',
                language TEXT DEFAULT '',    -- for code snippets
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_user_id ON items(user_id)
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_tags ON items(tags)
        """)
        await db.commit()


async def add_item(
    user_id: int,
    item_type: str,
    content: str,
    title: Optional[str] = None,
    tags: Optional[str] = None,
    language: Optional[str] = None,
) -> int:
    now = datetime.utcnow().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            INSERT INTO items (user_id, type, title, content, tags, language, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, item_type, title or "", content, tags or "", language or "", now, now),
        )
        await db.commit()
        return cursor.lastrowid


async def get_items(user_id: int, item_type: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if item_type:
            cursor = await db.execute(
                "SELECT * FROM items WHERE user_id = ? AND type = ? ORDER BY id DESC LIMIT ?",
                (user_id, item_type, limit),
            )
        else:
            cursor = await db.execute(
                "SELECT * FROM items WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def get_item(item_id: int, user_id: int) -> Optional[Dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM items WHERE id = ? AND user_id = ?",
            (item_id, user_id),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def delete_item(item_id: int, user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "DELETE FROM items WHERE id = ? AND user_id = ?",
            (item_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0


async def search_items(user_id: int, query: str, limit: int = 30) -> List[Dict[str, Any]]:
    q = f"%{query}%"
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT * FROM items
            WHERE user_id = ?
              AND (content LIKE ? OR title LIKE ? OR tags LIKE ?)
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, q, q, q, limit),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def get_all_tags(user_id: int) -> List[str]:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT tags FROM items WHERE user_id = ? AND tags != ''",
            (user_id,),
        )
        rows = await cursor.fetchall()
        tags_set = set()
        for (tags_str,) in rows:
            for tag in tags_str.replace(",", " ").split():
                tag = tag.strip().lstrip("#")
                if tag:
                    tags_set.add(tag.lower())
        return sorted(tags_set)


async def get_stats(user_id: int) -> Dict[str, int]:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT type, COUNT(*) as cnt FROM items WHERE user_id = ? GROUP BY type",
            (user_id,),
        )
        rows = await cursor.fetchall()
        stats = {"total": 0, "link": 0, "note": 0, "code": 0, "other": 0}
        for typ, cnt in rows:
            stats[typ] = cnt
            stats["total"] += cnt
        return stats


async def export_all(user_id: int) -> List[Dict[str, Any]]:
    return await get_items(user_id, limit=10000)
