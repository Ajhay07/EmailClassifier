import sqlite3
import os
import datetime

# Vercel's filesystem is read-only except /tmp, and /tmp resets between
# cold starts, so the demo DB there is intentionally ephemeral.
if os.environ.get("VERCEL"):
    DB_PATH = "/tmp/emails.db"
else:
    DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "emails.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS emails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender TEXT,
            subject TEXT,
            body TEXT,
            predicted_category TEXT,
            confidence REAL,
            final_category TEXT,
            corrected INTEGER DEFAULT 0,
            created_at TEXT
        )
    """)
    # Lightweight migrations: add columns an older DB may predate.
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(emails)").fetchall()]
    if "processing_ms" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN processing_ms REAL DEFAULT 0")
    if "gmail_id" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN gmail_id TEXT")
    if "source" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN source TEXT DEFAULT 'manual'")
    conn.commit()
    conn.close()


def insert_email(sender, subject, body, predicted_category, confidence,
                 processing_ms=0, gmail_id=None, source="manual"):
    conn = get_connection()
    conn.execute(
        """INSERT INTO emails (sender, subject, body, predicted_category, confidence, final_category, created_at, processing_ms, gmail_id, source)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (sender, subject, body, predicted_category, confidence, predicted_category,
         datetime.datetime.utcnow().isoformat(), processing_ms, gmail_id, source),
    )
    conn.commit()
    email_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    conn.close()
    return email_id


def list_emails(category=None):
    conn = get_connection()
    if category and category != "All":
        rows = conn.execute(
            "SELECT * FROM emails WHERE final_category = ? ORDER BY id DESC", (category,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM emails ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_category(email_id, new_category):
    conn = get_connection()
    conn.execute(
        "UPDATE emails SET final_category = ?, corrected = 1 WHERE id = ?",
        (new_category, email_id),
    )
    conn.commit()
    conn.close()


def get_corrected_examples():
    """Return (text, category) pairs for emails the user manually corrected,
    to be folded back into retraining."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT subject, body, final_category FROM emails WHERE corrected = 1"
    ).fetchall()
    conn.close()
    return [(f"{r['subject'] or ''} {r['body'] or ''}".strip(), r["final_category"]) for r in rows]


def delete_email(email_id):
    conn = get_connection()
    conn.execute("DELETE FROM emails WHERE id = ?", (email_id,))
    conn.commit()
    conn.close()


def existing_gmail_ids():
    conn = get_connection()
    rows = conn.execute("SELECT gmail_id FROM emails WHERE gmail_id IS NOT NULL").fetchall()
    conn.close()
    return {r["gmail_id"] for r in rows}


def counts_by_category():
    conn = get_connection()
    rows = conn.execute(
        "SELECT final_category AS category, COUNT(*) AS count FROM emails GROUP BY final_category ORDER BY count DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def dashboard_stats(total_categories):
    """Return headline metrics computed from real stored data."""
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) AS c FROM emails").fetchone()["c"]
    corrected = conn.execute("SELECT COUNT(*) AS c FROM emails WHERE corrected = 1").fetchone()["c"]
    avg_ms_row = conn.execute("SELECT AVG(processing_ms) AS a FROM emails WHERE processing_ms > 0").fetchone()
    conn.close()

    avg_ms = avg_ms_row["a"] or 0
    # Accuracy = share of classifications the user did NOT have to correct.
    accuracy = 100.0 if total == 0 else round((total - corrected) / total * 100, 1)

    return {
        "total": total,
        "corrected": corrected,
        "categories": total_categories,
        "accuracy": accuracy,
        "avg_seconds": round(avg_ms / 1000.0, 2),
    }
