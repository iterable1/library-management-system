"""Issue, return, renew, and overdue loan operations."""

from datetime import date, datetime, timedelta

import database
import fines
import reservations


LOAN_DAYS = 14
MAX_ACTIVE_LOANS = 5
MAX_RENEWALS = 1


def list_loans(include_returned=False):
    condition = "" if include_returned else "WHERE l.returned_at IS NULL"
    with database.connection() as conn:
        rows = conn.execute(
            """
            SELECT l.loan_id, l.book_id, b.title, l.member_id, m.name AS member_name,
                   l.borrowed_at, l.due_at, l.returned_at, l.renewals
            FROM loans l
            JOIN books b ON b.book_id = l.book_id
            JOIN members m ON m.member_id = l.member_id
            """ + condition + """
            ORDER BY l.returned_at IS NOT NULL, l.due_at, l.loan_id
            """
        ).fetchall()
        return [dict(row) for row in rows]


def issue_book(book_id, member_id):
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
        if conn.execute(
            "SELECT 1 FROM loans WHERE book_id = ? AND returned_at IS NULL",
            (book_id,),
        ).fetchone():
            raise ValueError("This book is already borrowed.")

        ready = conn.execute(
            """
            SELECT member_id FROM reservations
            WHERE book_id = ? AND status = 'ready'
            ORDER BY created_at, reservation_id LIMIT 1
            """,
            (book_id,),
        ).fetchone()
        if ready and ready["member_id"] != member_id:
            raise ValueError("This book is reserved for another member.")
        active_count = conn.execute(
            "SELECT COUNT(*) FROM loans WHERE member_id = ? AND returned_at IS NULL",
            (member_id,),
        ).fetchone()[0]
        if active_count >= MAX_ACTIVE_LOANS:
            raise ValueError(
                "Member borrowing limit reached ({} books).".format(MAX_ACTIVE_LOANS)
            )

        today = date.today()
        borrowed_at = today.isoformat()
        due_at = (today + timedelta(days=LOAN_DAYS)).isoformat()
        cursor = conn.execute(
            """
            INSERT INTO loans (book_id, member_id, borrowed_at, due_at)
            VALUES (?, ?, ?, ?)
            """,
            (book_id, member_id, borrowed_at, due_at),
        )
        if ready:
            conn.execute(
                """
                UPDATE reservations SET status = 'fulfilled'
                WHERE book_id = ? AND member_id = ? AND status = 'ready'
                """,
                (book_id, member_id),
            )
        return cursor.lastrowid


def return_book(loan_id, returned_on=None):
    return_date = returned_on or date.today()
    if isinstance(return_date, str):
        return_date = datetime.strptime(return_date, "%Y-%m-%d").date()
    with database.connection() as conn:
        loan = conn.execute(
            "SELECT book_id, due_at FROM loans WHERE loan_id = ? AND returned_at IS NULL",
            (loan_id,),
        ).fetchone()
        if not loan:
            raise ValueError("Active loan not found.")
        conn.execute(
            "UPDATE loans SET returned_at = ? WHERE loan_id = ?",
            (return_date.isoformat(), loan_id),
        )
        reservations.promote_next(conn, loan["book_id"])
        return fines.calculate_fine(loan["due_at"], return_date)


def renew_loan(loan_id):
    with database.connection() as conn:
        loan = conn.execute(
            """
            SELECT book_id, due_at, renewals FROM loans
            WHERE loan_id = ? AND returned_at IS NULL
            """,
            (loan_id,),
        ).fetchone()
        if not loan:
            raise ValueError("Active loan not found.")
        if loan["renewals"] >= MAX_RENEWALS:
            raise ValueError("This loan has already been renewed.")
        if fines.overdue_days(loan["due_at"]) > 0:
            raise ValueError("Overdue books cannot be renewed.")
        if conn.execute(
            """
            SELECT 1 FROM reservations
            WHERE book_id = ? AND status IN ('waiting', 'ready')
            """,
            (loan["book_id"],),
        ).fetchone():
            raise ValueError("This book has a reservation and cannot be renewed.")
        current_due = datetime.strptime(loan["due_at"], "%Y-%m-%d").date()
        new_due = current_due + timedelta(days=LOAN_DAYS)
        conn.execute(
            "UPDATE loans SET due_at = ?, renewals = renewals + 1 WHERE loan_id = ?",
            (new_due.isoformat(), loan_id),
        )
        return new_due.isoformat()


def overdue_loans():
    today = date.today().isoformat()
    with database.connection() as conn:
        rows = conn.execute(
            """
            SELECT l.loan_id, l.book_id, b.title, l.member_id, m.name AS member_name,
                   l.due_at
            FROM loans l
            JOIN books b ON b.book_id = l.book_id
            JOIN members m ON m.member_id = l.member_id
            WHERE l.returned_at IS NULL AND l.due_at < ?
            ORDER BY l.due_at, l.loan_id
            """,
            (today,),
        ).fetchall()
        result = []
        for row in rows:
            loan = dict(row)
            loan["overdue_days"] = fines.overdue_days(loan["due_at"])
            loan["fine"] = fines.calculate_fine(loan["due_at"])
            result.append(loan)
        return result
