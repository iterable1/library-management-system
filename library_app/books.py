"""Book catalogue operations."""

from . import database


def add_book(title, author, isbn="", genre=""):
    title, author = title.strip(), author.strip()
    if not title or not author:
        raise ValueError("Title and author are required.")
    with database.connection() as conn:
        cursor = conn.execute(
            "INSERT INTO books (title, author, isbn, genre) VALUES (?, ?, ?, ?)",
            (title, author, isbn.strip(), genre.strip()),
        )
        return cursor.lastrowid


def list_books(query=""):
    term = "%" + query.strip() + "%"
    with database.connection() as conn:
        rows = conn.execute(
            """
            SELECT b.book_id, b.title, b.author, b.isbn, b.genre,
                   CASE WHEN l.loan_id IS NULL THEN 'Available' ELSE 'Borrowed' END
                       AS availability
            FROM books b
            LEFT JOIN loans l ON l.book_id = b.book_id AND l.returned_at IS NULL
            WHERE b.is_active = 1
              AND (? = '%%' OR b.title LIKE ? OR b.author LIKE ?
                   OR b.isbn LIKE ? OR b.genre LIKE ?)
            ORDER BY b.title COLLATE NOCASE, b.book_id
            """,
            (term, term, term, term, term),
        ).fetchall()
        return [dict(row) for row in rows]


def update_book(book_id, title, author, isbn="", genre=""):
    title, author = title.strip(), author.strip()
    if not title or not author:
        raise ValueError("Title and author are required.")
    with database.connection() as conn:
        cursor = conn.execute(
            """
            UPDATE books SET title = ?, author = ?, isbn = ?, genre = ?
            WHERE book_id = ? AND is_active = 1
            """,
            (title, author, isbn.strip(), genre.strip(), book_id),
        )
        if cursor.rowcount == 0:
            raise ValueError("The selected book no longer exists.")


def remove_book(book_id):
    with database.connection() as conn:
        active_loan = conn.execute(
            "SELECT 1 FROM loans WHERE book_id = ? AND returned_at IS NULL",
            (book_id,),
        ).fetchone()
        if active_loan:
            raise ValueError("Return this book before removing it from the catalogue.")
        cursor = conn.execute(
            "UPDATE books SET is_active = 0 WHERE book_id = ? AND is_active = 1",
            (book_id,),
        )
        if cursor.rowcount == 0:
            raise ValueError("The selected book no longer exists.")
        conn.execute(
            """
            UPDATE reservations SET status = 'cancelled'
            WHERE book_id = ? AND status IN ('waiting', 'ready')
            """,
            (book_id,),
        )
