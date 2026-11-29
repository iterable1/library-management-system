"""SQLite schema and connection management for the library."""

from contextlib import contextmanager
from datetime import date, timedelta
import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__file__).resolve().parent.parent / "library.db"


@contextmanager
def connection():
    """Open a transaction and always close its SQLite connection."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize():
    with connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS books (
                book_id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                isbn TEXT NOT NULL DEFAULT '',
                genre TEXT NOT NULL DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
            );

            CREATE TABLE IF NOT EXISTS members (
                member_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL DEFAULT '',
                phone TEXT NOT NULL DEFAULT '',
                joined_at TEXT NOT NULL DEFAULT (datetime('now')),
                is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
            );

            CREATE TABLE IF NOT EXISTS loans (
                loan_id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id INTEGER NOT NULL REFERENCES books(book_id) ON DELETE RESTRICT,
                member_id INTEGER NOT NULL REFERENCES members(member_id) ON DELETE RESTRICT,
                borrowed_at TEXT NOT NULL,
                due_at TEXT NOT NULL,
                returned_at TEXT,
                renewals INTEGER NOT NULL DEFAULT 0
            );

            CREATE INDEX IF NOT EXISTS idx_loans_active_book
                ON loans(book_id, returned_at);
            CREATE INDEX IF NOT EXISTS idx_loans_active_member
                ON loans(member_id, returned_at);

            CREATE TABLE IF NOT EXISTS reservations (
                reservation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id INTEGER NOT NULL REFERENCES books(book_id) ON DELETE RESTRICT,
                member_id INTEGER NOT NULL REFERENCES members(member_id) ON DELETE RESTRICT,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'waiting'
                    CHECK (status IN ('waiting', 'ready', 'fulfilled', 'cancelled'))
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_reservations_active_member_book
                ON reservations(book_id, member_id)
                WHERE status IN ('waiting', 'ready');
            CREATE INDEX IF NOT EXISTS idx_reservations_queue
                ON reservations(book_id, status, created_at);

            CREATE TABLE IF NOT EXISTS app_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS librarians (
                librarian_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                designation TEXT NOT NULL,
                is_admin INTEGER NOT NULL DEFAULT 0 CHECK (is_admin IN (0, 1)),
                is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
                is_default_password INTEGER NOT NULL DEFAULT 0
                    CHECK (is_default_password IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS librarian_permissions (
                librarian_id INTEGER NOT NULL REFERENCES librarians(librarian_id)
                    ON DELETE CASCADE,
                permission TEXT NOT NULL,
                PRIMARY KEY (librarian_id, permission)
            );
            """
        )


_DEMO_BOOKS = (
    ("Pride and Prejudice", "Jane Austen", "9780141439518", "Classic Romance"),
    ("Frankenstein", "Mary Shelley", "9780141439471", "Gothic Fiction"),
    ("The Great Gatsby", "F. Scott Fitzgerald", "9780743273565", "Classic Fiction"),
    ("The Hobbit", "J. R. R. Tolkien", "9780547928227", "Fantasy"),
    ("The Catcher in the Rye", "J. D. Salinger", "9780316769488", "Classic Fiction"),
    ("To Kill a Mockingbird", "Harper Lee", "9780061120084", "Classic Fiction"),
    ("1984", "George Orwell", "9780451524935", "Dystopian Fiction"),
    ("The Lord of the Rings", "J. R. R. Tolkien", "9780544003415", "Fantasy"),
    ("Animal Farm", "George Orwell", "9780451526342", "Political Fiction"),
    ("The Little Prince", "Antoine de Saint-Exupery", "9780156012195", "Fable"),
    ("The Time Machine", "H. G. Wells", "9780141439976", "Science Fiction"),
    ("Lord of the Flies", "William Golding", "9780399501487", "Classic Fiction"),
    ("Brave New World", "Aldous Huxley", "9780060850524", "Science Fiction"),
    ("Dune", "Frank Herbert", "9780441172719", "Science Fiction"),
    ("Moby-Dick", "Herman Melville", "9780142437247", "Adventure"),
    ("The Odyssey", "Homer", "9780140268867", "Epic Poetry"),
    ("The Iliad", "Homer", "9780140275360", "Epic Poetry"),
    ("Crime and Punishment", "Fyodor Dostoevsky", "9780140449136", "Classic Fiction"),
    ("Great Expectations", "Charles Dickens", "9780141439563", "Classic Fiction"),
    ("Wuthering Heights", "Emily Bronte", "9780141439556", "Classic Romance"),
    ("Dracula", "Bram Stoker", "9780141439846", "Gothic Fiction"),
    ("The Picture of Dorian Gray", "Oscar Wilde", "9780141439570", "Gothic Fiction"),
    ("Jane Eyre", "Charlotte Bronte", "9780141441146", "Classic Romance"),
    (
        "Around the World in Eighty Days",
        "Jules Verne",
        "9780140449068",
        "Adventure",
    ),
    ("The War of the Worlds", "H. G. Wells", "9780141441030", "Science Fiction"),
    (
        "The Adventures of Sherlock Holmes",
        "Arthur Conan Doyle",
        "9780140437713",
        "Mystery",
    ),
    ("The Scarlet Letter", "Nathaniel Hawthorne", "9780142437261", "Classic Fiction"),
)


def _is_valid_isbn13(isbn):
    return (
        len(isbn) == 13
        and isbn.isdigit()
        and sum(
            int(digit) * (1 if index % 2 == 0 else 3)
            for index, digit in enumerate(isbn[:12])
        )
        % 10
        == (10 - int(isbn[12])) % 10
    )


def _insert_demo_data(conn):
    if any(not _is_valid_isbn13(record[2]) for record in _DEMO_BOOKS):
        raise ValueError("The demo catalogue contains an invalid ISBN-13.")

    book_ids = []
    for title, author, isbn, genre in _DEMO_BOOKS:
        for _ in range(4):
            cursor = conn.execute(
                """
                INSERT INTO books (title, author, isbn, genre)
                VALUES (?, ?, ?, ?)
                """,
                (title, author, isbn, genre),
            )
            book_ids.append(cursor.lastrowid)

    first_names = (
        "Alex", "Jamie", "Taylor", "Riley", "Casey", "Morgan", "Jordan",
        "Avery", "Parker", "Quinn", "Harper", "Drew", "Cameron", "Reese",
        "Rowan", "Elliot", "Skyler", "Robin", "Emerson", "Finley",
    )
    surnames = ("Morgan", "Rivera", "Chen")
    member_ids = []
    for index in range(60):
        name = "{} {}".format(first_names[index % len(first_names)], surnames[index // 20])
        cursor = conn.execute(
            """
            INSERT INTO members (name, email, phone)
            VALUES (?, ?, ?)
            """,
            (
                name,
                "member{:03d}@example.test".format(index + 1),
                "555-01{:02d}".format(index + 1),
            ),
        )
        member_ids.append(cursor.lastrowid)

    today = date.today()
    loans = []
    for index in range(35):
        borrowed_days_ago = 17 if 12 <= index < 22 else (10 if index < 12 else 6)
        borrowed_at = today - timedelta(days=borrowed_days_ago)
        loans.append(
            (
                book_ids[index],
                member_ids[index],
                borrowed_at.isoformat(),
                (borrowed_at + timedelta(days=14)).isoformat(),
                None,
            )
        )

    for index in range(30):
        borrowed_at = today - timedelta(days=45 + index)
        due_at = borrowed_at + timedelta(days=14)
        returned_at = due_at + timedelta(days=index % 6)
        loans.append(
            (
                book_ids[35 + index],
                member_ids[35 + index % 15],
                borrowed_at.isoformat(),
                due_at.isoformat(),
                returned_at.isoformat(),
            )
        )

    conn.executemany(
        """
        INSERT INTO loans (book_id, member_id, borrowed_at, due_at, returned_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        loans,
    )

    conn.executemany(
        """
        INSERT INTO reservations (book_id, member_id, created_at, status)
        VALUES (?, ?, ?, 'waiting')
        """,
        [
            (
                book_ids[12 + index],
                member_ids[35 + index],
                (today - timedelta(days=index)).isoformat(),
            )
            for index in range(15)
        ],
    )
    conn.execute(
        "INSERT INTO app_metadata (key, value) VALUES ('demo_data_seeded', 'v2')"
    )
    return {
        "books": len(book_ids),
        "members": len(member_ids),
        "loans": len(loans),
        "active_loans": 35,
        "reservations": 15,
    }


def seed_demo_data():
    """Insert the large starter dataset once, and only into an empty database."""
    with connection() as conn:
        seeded = conn.execute(
            "SELECT 1 FROM app_metadata WHERE key = 'demo_data_seeded'"
        ).fetchone()
        if seeded:
            return False

        has_records = any(
            conn.execute("SELECT EXISTS (SELECT 1 FROM {})".format(table)).fetchone()[0]
            for table in ("books", "members", "loans", "reservations")
        )
        if has_records:
            conn.execute(
                """
                INSERT INTO app_metadata (key, value)
                VALUES ('demo_data_seeded', 'skipped_existing_data')
                """
            )
            return False

        _insert_demo_data(conn)
        return True


def replace_demo_data():
    """Explicitly replace database rows with demo data without changing the schema."""
    with connection() as conn:
        for table in (
            "reservations",
            "loans",
            "librarian_permissions",
            "librarians",
            "books",
            "members",
            "app_metadata",
        ):
            conn.execute("DELETE FROM {}".format(table))
        conn.execute("DELETE FROM sqlite_sequence")
        counts = _insert_demo_data(conn)

    from . import authentication

    authentication.ensure_default_admin()
    with connection() as conn:
        admin_id = conn.execute(
            "SELECT librarian_id FROM librarians WHERE username = 'default'"
        ).fetchone()["librarian_id"]
    credentials = authentication.seed_demo_librarians(admin_id)
    return {"counts": counts, "librarians": credentials}


if __name__ == "__main__":
    initialize()
    added = seed_demo_data()
    from .authentication import ensure_default_admin

    ensure_default_admin()
    print("Library database is ready. Demo data {}.".format(
        "was added" if added else "was already present or skipped"
    ))
