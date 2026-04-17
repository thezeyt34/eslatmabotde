import sqlite3
import time
from config import DB_NAME


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS saved_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            keyword TEXT NOT NULL,
            category TEXT NOT NULL,
            content_type TEXT NOT NULL,
            content_value TEXT NOT NULL,
            caption TEXT,
            preview TEXT,
            created_at INTEGER NOT NULL,
            UNIQUE(user_id, keyword)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            content_type TEXT NOT NULL,
            content_value TEXT NOT NULL,
            caption TEXT,
            preview TEXT,
            remind_at INTEGER NOT NULL,
            is_done INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL
        )
    """)

    conn.commit()

    # миграции для старых баз
    try:
        cur.execute("ALTER TABLE saved_items ADD COLUMN category TEXT NOT NULL DEFAULT 'Без категории'")
        conn.commit()
    except sqlite3.OperationalError:
        pass

    conn.close()


def save_item(user_id: int, keyword: str, category: str, content_type: str, content_value: str, caption: str | None, preview: str):
    conn = get_connection()
    cur = conn.cursor()

    now_ts = int(time.time())

    cur.execute("""
        INSERT INTO saved_items (user_id, keyword, category, content_type, content_value, caption, preview, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id, keyword)
        DO UPDATE SET
            category=excluded.category,
            content_type=excluded.content_type,
            content_value=excluded.content_value,
            caption=excluded.caption,
            preview=excluded.preview,
            created_at=excluded.created_at
    """, (user_id, keyword, category, content_type, content_value, caption, preview, now_ts))

    conn.commit()
    conn.close()


def get_saved_categories(user_id: int) -> list[str]:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT DISTINCT category
        FROM saved_items
        WHERE user_id = ?
        ORDER BY category COLLATE NOCASE ASC
    """, (user_id,))

    rows = [row["category"] for row in cur.fetchall()]
    conn.close()
    return rows


def get_saved_items(user_id: int, category: str | None = None) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()

    if category:
        cur.execute("""
            SELECT id, keyword, category, preview, created_at
            FROM saved_items
            WHERE user_id = ? AND category = ?
            ORDER BY created_at DESC
        """, (user_id, category))
    else:
        cur.execute("""
            SELECT id, keyword, category, preview, created_at
            FROM saved_items
            WHERE user_id = ?
            ORDER BY created_at DESC
        """, (user_id,))

    rows = [dict(row) for row in cur.fetchall()]
    conn.close()
    return rows


def get_saved_item_by_id(user_id: int, item_id: int) -> dict | None:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT *
        FROM saved_items
        WHERE user_id = ? AND id = ?
    """, (user_id, item_id))

    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def delete_saved_item(user_id: int, item_id: int) -> bool:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        DELETE FROM saved_items
        WHERE user_id = ? AND id = ?
    """, (user_id, item_id))

    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def create_reminder(user_id: int, content_type: str, content_value: str, caption: str | None, preview: str, remind_at: int) -> int:
    conn = get_connection()
    cur = conn.cursor()

    now_ts = int(time.time())

    cur.execute("""
        INSERT INTO reminders (user_id, content_type, content_value, caption, preview, remind_at, is_done, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?)
    """, (user_id, content_type, content_value, caption, preview, remind_at, now_ts))

    reminder_id = cur.lastrowid
    conn.commit()
    conn.close()
    return reminder_id


def get_reminder_by_id(user_id: int, reminder_id: int) -> dict | None:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT *
        FROM reminders
        WHERE user_id = ? AND id = ?
    """, (user_id, reminder_id))

    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def get_pending_reminders() -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT *
        FROM reminders
        WHERE is_done = 0
        ORDER BY remind_at ASC
    """)

    rows = [dict(row) for row in cur.fetchall()]
    conn.close()
    return rows


def get_user_pending_reminders(user_id: int) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT *
        FROM reminders
        WHERE user_id = ? AND is_done = 0
        ORDER BY remind_at ASC
    """, (user_id,))

    rows = [dict(row) for row in cur.fetchall()]
    conn.close()
    return rows


def mark_reminder_done(reminder_id: int):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        UPDATE reminders
        SET is_done = 1
        WHERE id = ?
    """, (reminder_id,))

    conn.commit()
    conn.close()


def delete_reminder(user_id: int, reminder_id: int) -> bool:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        DELETE FROM reminders
        WHERE user_id = ? AND id = ?
    """, (user_id, reminder_id))

    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def update_reminder_time(user_id: int, reminder_id: int, remind_at: int) -> bool:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        UPDATE reminders
        SET remind_at = ?, is_done = 0
        WHERE user_id = ? AND id = ?
    """, (remind_at, user_id, reminder_id))

    updated = cur.rowcount > 0
    conn.commit()
    conn.close()
    return updated