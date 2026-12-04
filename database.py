"""SQLite database access layer for the Personal Expense Tracker."""

from __future__ import annotations

import os
import sqlite3
from typing import Any

CATEGORIES: tuple[str, ...] = (
    "Food",
    "Transport",
    "Shopping",
    "Bills",
    "Entertainment",
    "Other",
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "expenses.db")


def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with Row factory and foreign keys enabled."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    """Create the expenses table and supporting indexes if they do not exist."""
    db_dir = os.path.dirname(os.path.abspath(db_path))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    category_list = ", ".join(f"'{cat}'" for cat in CATEGORIES)
    with get_connection(db_path) as conn:
        conn.executescript(
            f"""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                category TEXT NOT NULL CHECK (category IN ({category_list})),
                date TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_expenses_date
                ON expenses (date DESC, id DESC);

            CREATE INDEX IF NOT EXISTS idx_expenses_category
                ON expenses (category);
            """
        )


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a SQLite Row into a JSON-serializable expense dictionary."""
    amount_paise = int(row["amount_paise"])
    return {
        "id": int(row["id"]),
        "title": row["title"],
        "amount_paise": amount_paise,
        "amount": round(amount_paise / 100.0, 2),
        "category": row["category"],
        "date": row["date"],
        "note": row["note"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _escape_like(term: str) -> str:
    """Escape SQLite LIKE wildcard characters."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_expenses(
    db_path: str,
    category: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    """Return expenses matching optional filters, ordered newest date first."""
    clauses: list[str] = []
    params: list[Any] = []

    if category:
        clauses.append("category = ?")
        params.append(category)

    if from_date:
        clauses.append("date >= ?")
        params.append(from_date)

    if to_date:
        clauses.append("date <= ?")
        params.append(to_date)

    if search:
        clauses.append("LOWER(title) LIKE ? ESCAPE '\\'")
        params.append(f"%{_escape_like(search.lower())}%")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = (
        "SELECT id, title, amount_paise, category, date, note, created_at, updated_at "
        f"FROM expenses {where_sql} "
        "ORDER BY date DESC, id DESC"
    )

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()

    return [row_to_dict(row) for row in rows]


def get_expense(db_path: str, expense_id: int) -> dict[str, Any] | None:
    """Fetch a single expense by ID, or None if not found."""
    query = (
        "SELECT id, title, amount_paise, category, date, note, created_at, updated_at "
        "FROM expenses WHERE id = ?"
    )
    with get_connection(db_path) as conn:
        row = conn.execute(query, (expense_id,)).fetchone()
    return row_to_dict(row) if row is not None else None


def create_expense(
    db_path: str,
    title: str,
    amount_paise: int,
    category: str,
    expense_date: str,
    note: str = "",
) -> dict[str, Any]:
    """Insert a new expense and return the created record."""
    insert_sql = (
        "INSERT INTO expenses (title, amount_paise, category, date, note) "
        "VALUES (?, ?, ?, ?, ?)"
    )
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            insert_sql, (title, amount_paise, category, expense_date, note)
        )
        new_id = cursor.lastrowid
        row = conn.execute(
            "SELECT id, title, amount_paise, category, date, note, created_at, updated_at "
            "FROM expenses WHERE id = ?",
            (new_id,),
        ).fetchone()
    return row_to_dict(row)


def update_expense(
    db_path: str,
    expense_id: int,
    title: str,
    amount_paise: int,
    category: str,
    expense_date: str,
    note: str = "",
) -> dict[str, Any] | None:
    """Update an existing expense by ID, returning the updated record or None."""
    update_sql = (
        "UPDATE expenses "
        "SET title = ?, amount_paise = ?, category = ?, date = ?, note = ?, "
        "updated_at = datetime('now') "
        "WHERE id = ?"
    )
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            update_sql, (title, amount_paise, category, expense_date, note, expense_id)
        )
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT id, title, amount_paise, category, date, note, created_at, updated_at "
            "FROM expenses WHERE id = ?",
            (expense_id,),
        ).fetchone()
    return row_to_dict(row)


def delete_expense(db_path: str, expense_id: int) -> bool:
    """Delete an expense by ID. Returns True if a row was deleted."""
    with get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    return cursor.rowcount > 0


def get_monthly_summary(db_path: str, year_month: str) -> dict[str, Any]:
    """Compute total spending and category-wise breakdown for YYYY-MM."""
    query = (
        "SELECT category, COALESCE(SUM(amount_paise), 0) AS total_paise, COUNT(*) AS count "
        "FROM expenses "
        "WHERE substr(date, 1, 7) = ? "
        "GROUP BY category"
    )
    with get_connection(db_path) as conn:
        rows = conn.execute(query, (year_month,)).fetchall()

    totals_by_cat: dict[str, tuple[int, int]] = {
        row["category"]: (int(row["total_paise"]), int(row["count"])) for row in rows
    }

    total_paise = sum(item[0] for item in totals_by_cat.values())
    expense_count = sum(item[1] for item in totals_by_cat.values())

    breakdown: list[dict[str, Any]] = []
    for cat in CATEGORIES:
        cat_paise, cat_count = totals_by_cat.get(cat, (0, 0))
        percentage = round((cat_paise / total_paise) * 100, 1) if total_paise > 0 else 0.0
        breakdown.append(
            {
                "category": cat,
                "total_paise": cat_paise,
                "total_amount": round(cat_paise / 100.0, 2),
                "count": cat_count,
                "percentage": percentage,
            }
        )

    breakdown.sort(key=lambda item: (-item["total_paise"], CATEGORIES.index(item["category"])))

    return {
        "month": year_month,
        "total_paise": total_paise,
        "total_amount": round(total_paise / 100.0, 2),
        "expense_count": expense_count,
        "categories": breakdown,
    }
