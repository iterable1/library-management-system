"""Reservation queue operations for unavailable book copies."""

from datetime import date

from . import database


def promote_next(conn, book_id):
    reservation = conn.execute(
        """
        SELECT reservation_id FROM reservations
        WHERE book_id = ? AND status = 'waiting'
        ORDER BY created_at, reservation_id LIMIT 1
        """,
        (book_id,),
    ).fetchone()
    if reservation:
        conn.execute(
            "UPDATE reservations SET status = 'ready' WHERE reservation_id = ?",
            (reservation["reservation_id"],),
        )


def list_reservations():
    with database.connection() as conn:
        rows = conn.execute(
            """
            SELECT r.reservation_id, r.book_id, b.title, r.member_id,
                   m.name AS member_name, r.created_at, r.status
            FROM reservations r
            JOIN books b ON b.book_id = r.book_id
            JOIN members m ON m.member_id = r.member_id
            WHERE r.status IN ('waiting', 'ready')
            ORDER BY r.created_at, r.reservation_id
            """
        ).fetchall()
        return [dict(row) for row in rows]


def reserve_book(book_id, member_id):
    with database.connection() as conn:
        book = conn.execute(
            "SELECT is_active FROM books WHERE book_id = ?", (book_id,)
        ).fetchone()
        member = conn.execute(
            "SELECT is_active FROM members WHERE member_id = ?", (member_id,)
        ).fetchone()
        if not book or not book["is_active"]:
            raise ValueError("Book not found in the active catalogue.")
        if not member or not member["is_active"]:
            raise ValueError("Member not found or inactive.")
        if not conn.execute(
            "SELECT 1 FROM loans WHERE book_id = ? AND returned_at IS NULL",
            (book_id,),
        ).fetchone():
            raise ValueError("Only a currently borrowed book can be reserved.")
        if conn.execute(
            """
            SELECT 1 FROM reservations
            WHERE book_id = ? AND member_id = ? AND status IN ('waiting', 'ready')
            """,
            (book_id, member_id),
        ).fetchone():
            raise ValueError("This member already has an active reservation.")
        cursor = conn.execute(
            """
            INSERT INTO reservations (book_id, member_id, created_at, status)
            VALUES (?, ?, ?, 'waiting')
            """,
            (book_id, member_id, date.today().isoformat()),
        )
        return cursor.lastrowid


def cancel_reservation(reservation_id):
    with database.connection() as conn:
        reservation = conn.execute(
            """
            SELECT book_id, status FROM reservations
            WHERE reservation_id = ? AND status IN ('waiting', 'ready')
            """,
            (reservation_id,),
        ).fetchone()
        if not reservation:
            raise ValueError("Active reservation not found.")
        conn.execute(
            """
            UPDATE reservations SET status = 'cancelled'
            WHERE reservation_id = ?
            """,
            (reservation_id,),
        )
        if reservation["status"] == "ready":
            promote_next(conn, reservation["book_id"])
