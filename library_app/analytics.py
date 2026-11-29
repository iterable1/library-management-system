"""Simple catalogue and circulation summaries."""

from . import database


def summary():
    with database.connection() as conn:
        books = conn.execute(
            "SELECT COUNT(*) FROM books WHERE is_active = 1"
        ).fetchone()[0]
        available = conn.execute(
            """
            SELECT COUNT(*) FROM books b
            WHERE b.is_active = 1 AND NOT EXISTS (
                SELECT 1 FROM loans l
                WHERE l.book_id = b.book_id AND l.returned_at IS NULL
            )
            """
        ).fetchone()[0]
        members = conn.execute(
            "SELECT COUNT(*) FROM members WHERE is_active = 1"
        ).fetchone()[0]
        active_loans = conn.execute(
            "SELECT COUNT(*) FROM loans WHERE returned_at IS NULL"
        ).fetchone()[0]
        returned_loans = conn.execute(
            "SELECT COUNT(*) FROM loans WHERE returned_at IS NOT NULL"
        ).fetchone()[0]
        return {
            "books": books,
            "available": available,
            "borrowed": books - available,
            "members": members,
            "active_loans": active_loans,
            "returned_loans": returned_loans,
        }
