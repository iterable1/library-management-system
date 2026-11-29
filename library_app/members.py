"""Library member registration and history operations."""

from . import database, reservations


def add_member(name, email="", phone=""):
    name = name.strip()
    if not name:
        raise ValueError("Member name is required.")
    with database.connection() as conn:
        cursor = conn.execute(
            "INSERT INTO members (name, email, phone) VALUES (?, ?, ?)",
            (name, email.strip(), phone.strip()),
        )
        return cursor.lastrowid


def list_members(query=""):
    term = "%" + query.strip() + "%"
    with database.connection() as conn:
        rows = conn.execute(
            """
            SELECT member_id, name, email, phone, joined_at
            FROM members
            WHERE is_active = 1 AND (? = '%%' OR name LIKE ? OR email LIKE ?
                                     OR phone LIKE ?)
            ORDER BY name COLLATE NOCASE, member_id
            """,
            (term, term, term, term),
        ).fetchall()
        return [dict(row) for row in rows]


def remove_member(member_id):
    with database.connection() as conn:
        active_loan = conn.execute(
            "SELECT 1 FROM loans WHERE member_id = ? AND returned_at IS NULL",
            (member_id,),
        ).fetchone()
        if active_loan:
            raise ValueError("This member must return all borrowed books first.")
        ready_books = conn.execute(
            """
            SELECT book_id FROM reservations
            WHERE member_id = ? AND status = 'ready'
            """,
            (member_id,),
        ).fetchall()
        cursor = conn.execute(
            "UPDATE members SET is_active = 0 WHERE member_id = ? AND is_active = 1",
            (member_id,),
        )
        if cursor.rowcount == 0:
            raise ValueError("The selected member no longer exists.")
        conn.execute(
            """
            UPDATE reservations SET status = 'cancelled'
            WHERE member_id = ? AND status IN ('waiting', 'ready')
            """,
            (member_id,),
        )
        for reservation in ready_books:
            reservations.promote_next(conn, reservation["book_id"])


def borrowing_history(member_id):
    with database.connection() as conn:
        rows = conn.execute(
            """
            SELECT l.loan_id, b.book_id, b.title, l.borrowed_at, l.due_at,
                   l.returned_at, l.renewals
            FROM loans l
            JOIN books b ON b.book_id = l.book_id
            WHERE l.member_id = ?
            ORDER BY l.borrowed_at DESC, l.loan_id DESC
            """,
            (member_id,),
        ).fetchall()
        return [dict(row) for row in rows]
