"""Authentication and administrator-controlled librarian accounts."""

import hashlib
import hmac
import secrets
import sqlite3

from . import database


PASSWORD_ITERATIONS = 310_000
MIN_PASSWORD_LENGTH = 8

PERMISSIONS = {
    "books.view": "View catalogue",
    "books.manage": "Manage catalogue",
    "members.view": "View members and history",
    "members.manage": "Register and remove members",
    "borrowing.view": "View loans and overdue books",
    "borrowing.manage": "Issue, renew and return books",
    "reservations.view": "View reservations",
    "reservations.manage": "Place and cancel reservations",
    "analytics.view": "View library overview",
}

_MANAGE_VIEW_PAIRS = (
    ("books.manage", "books.view"),
    ("members.manage", "members.view"),
    ("borrowing.manage", "borrowing.view"),
    ("reservations.manage", "reservations.view"),
)


def _password_hash(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    ).hex()


def _validate_password(password):
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            "Passwords must be at least {} characters long.".format(MIN_PASSWORD_LENGTH)
        )


def _normalize_permissions(permissions):
    selected = set(permissions)
    unknown = selected - set(PERMISSIONS)
    if unknown:
        raise ValueError("Unknown permission: {}".format(sorted(unknown)[0]))
    for manage, view in _MANAGE_VIEW_PAIRS:
        if manage in selected:
            selected.add(view)
    return sorted(selected)


def _require_admin(conn, librarian_id):
    account = conn.execute(
        """
        SELECT is_admin, is_active FROM librarians
        WHERE librarian_id = ?
        """,
        (librarian_id,),
    ).fetchone()
    if not account or not account["is_active"] or not account["is_admin"]:
        raise PermissionError("Administrator access is required.")


def ensure_default_admin():
    """Create the requested default account unless an administrator already exists."""
    with database.connection() as conn:
        if conn.execute(
            "SELECT 1 FROM librarians WHERE is_admin = 1 AND is_active = 1"
        ).fetchone():
            return False
        if conn.execute(
            "SELECT 1 FROM librarians WHERE username = 'default'"
        ).fetchone():
            raise RuntimeError(
                "The username 'default' is already assigned to a non-admin account."
            )

        salt = secrets.token_bytes(16)
        conn.execute(
            """
            INSERT INTO librarians (
                username, password_salt, password_hash, full_name, designation,
                is_admin, is_default_password
            ) VALUES (?, ?, ?, ?, ?, 1, 1)
            """,
            (
                "default",
                salt.hex(),
                _password_hash("default", salt),
                "Library Administrator",
                "Administrator",
            ),
        )
        return True


def authenticate(username, password):
    username = username.strip()
    if not username or not password:
        return None
    with database.connection() as conn:
        account = conn.execute(
            """
            SELECT librarian_id, username, password_salt, password_hash,
                   full_name, designation, is_admin, is_default_password
            FROM librarians
            WHERE username = ? AND is_active = 1
            """,
            (username,),
        ).fetchone()
        if not account:
            return None
        candidate = _password_hash(password, bytes.fromhex(account["password_salt"]))
        if not hmac.compare_digest(candidate, account["password_hash"]):
            return None
        result = dict(account)
        result.pop("password_salt")
        result.pop("password_hash")
        result["is_admin"] = bool(result["is_admin"])
        result["is_default_password"] = bool(result["is_default_password"])
        result["permissions"] = [
            row["permission"]
            for row in conn.execute(
                "SELECT permission FROM librarian_permissions WHERE librarian_id = ?",
                (result["librarian_id"],),
            )
        ]
        return result


def default_password_active():
    with database.connection() as conn:
        return bool(
            conn.execute(
                """
                SELECT 1 FROM librarians
                WHERE username = 'default' AND is_active = 1
                  AND is_default_password = 1
                """
            ).fetchone()
        )


def has_permission(account, permission):
    return account["is_admin"] or permission in account["permissions"]


def list_librarians(actor_id):
    with database.connection() as conn:
        _require_admin(conn, actor_id)
        rows = conn.execute(
            """
            SELECT librarian_id, username, full_name, designation
            FROM librarians
            WHERE is_admin = 0 AND is_active = 1
            ORDER BY username COLLATE NOCASE
            """
        ).fetchall()
        accounts = []
        for row in rows:
            account = dict(row)
            account["permissions"] = [
                permission["permission"]
                for permission in conn.execute(
                    """
                    SELECT permission FROM librarian_permissions
                    WHERE librarian_id = ? ORDER BY permission
                    """,
                    (account["librarian_id"],),
                )
            ]
            accounts.append(account)
        return accounts


def create_librarian(actor_id, username, password, full_name, designation, permissions):
    username, full_name, designation = (
        username.strip(),
        full_name.strip(),
        designation.strip(),
    )
    if not username or not full_name or not designation:
        raise ValueError("Username, full name, and designation are required.")
    _validate_password(password)
    selected = _normalize_permissions(permissions)
    salt = secrets.token_bytes(16)
    try:
        with database.connection() as conn:
            _require_admin(conn, actor_id)
            cursor = conn.execute(
                """
                INSERT INTO librarians (
                    username, password_salt, password_hash, full_name, designation
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (username, salt.hex(), _password_hash(password, salt), full_name, designation),
            )
            librarian_id = cursor.lastrowid
            conn.executemany(
                """
                INSERT INTO librarian_permissions (librarian_id, permission)
                VALUES (?, ?)
                """,
                [(librarian_id, permission) for permission in selected],
            )
            return librarian_id
    except sqlite3.IntegrityError as error:
        raise ValueError("That username is already in use.") from error


def seed_demo_librarians(actor_id):
    """Create sample staff accounts and return their one-time generated passwords."""
    accounts = (
        (
            "catalogue",
            "Cameron Brooks",
            "Cataloguing Librarian",
            ("books.manage", "analytics.view"),
        ),
        (
            "circulation",
            "Morgan Hale",
            "Circulation Librarian",
            (
                "borrowing.manage",
                "books.view",
                "members.view",
                "reservations.view",
            ),
        ),
        (
            "membership",
            "Riley Chen",
            "Membership Librarian",
            ("members.manage", "analytics.view"),
        ),
        (
            "reservations",
            "Taylor Patel",
            "Reservations Librarian",
            ("reservations.manage", "books.view", "members.view"),
        ),
        (
            "reader-services",
            "Avery Smith",
            "Reader Services Librarian",
            ("borrowing.view", "books.view", "members.view", "reservations.view"),
        ),
        (
            "analyst",
            "Jordan Wright",
            "Library Analyst",
            ("analytics.view", "books.view", "borrowing.view"),
        ),
        (
            "assistant",
            "Sam Rivera",
            "Assistant Librarian",
            ("books.view", "members.view", "reservations.view"),
        ),
    )
    credentials = []
    for username, full_name, designation, permissions in accounts:
        password = secrets.token_urlsafe(15)
        create_librarian(
            actor_id,
            username,
            password,
            full_name,
            designation,
            permissions,
        )
        credentials.append(
            {
                "username": username,
                "password": password,
                "full_name": full_name,
                "designation": designation,
            }
        )
    return credentials


def update_librarian(actor_id, librarian_id, full_name, designation, permissions, password=""):
    full_name, designation = full_name.strip(), designation.strip()
    if not full_name or not designation:
        raise ValueError("Full name and designation are required.")
    if password:
        _validate_password(password)
    selected = _normalize_permissions(permissions)
    with database.connection() as conn:
        _require_admin(conn, actor_id)
        account = conn.execute(
            """
            SELECT 1 FROM librarians
            WHERE librarian_id = ? AND is_admin = 0 AND is_active = 1
            """,
            (librarian_id,),
        ).fetchone()
        if not account:
            raise ValueError("Librarian account not found.")
        conn.execute(
            "UPDATE librarians SET full_name = ?, designation = ? WHERE librarian_id = ?",
            (full_name, designation, librarian_id),
        )
        if password:
            salt = secrets.token_bytes(16)
            conn.execute(
                """
                UPDATE librarians
                SET password_salt = ?, password_hash = ?, is_default_password = 0
                WHERE librarian_id = ?
                """,
                (salt.hex(), _password_hash(password, salt), librarian_id),
            )
        conn.execute(
            "DELETE FROM librarian_permissions WHERE librarian_id = ?",
            (librarian_id,),
        )
        conn.executemany(
            "INSERT INTO librarian_permissions (librarian_id, permission) VALUES (?, ?)",
            [(librarian_id, permission) for permission in selected],
        )


def remove_librarian(actor_id, librarian_id):
    with database.connection() as conn:
        _require_admin(conn, actor_id)
        cursor = conn.execute(
            "DELETE FROM librarians WHERE librarian_id = ? AND is_admin = 0",
            (librarian_id,),
        )
        if cursor.rowcount == 0:
            raise ValueError("Librarian account not found or cannot be removed.")


def change_password(librarian_id, current_password, new_password):
    _validate_password(new_password)
    with database.connection() as conn:
        account = conn.execute(
            """
            SELECT password_salt, password_hash FROM librarians
            WHERE librarian_id = ? AND is_active = 1
            """,
            (librarian_id,),
        ).fetchone()
        if not account:
            raise ValueError("Librarian account not found.")
        current_hash = _password_hash(
            current_password, bytes.fromhex(account["password_salt"])
        )
        if not hmac.compare_digest(current_hash, account["password_hash"]):
            raise ValueError("Current password is incorrect.")
        salt = secrets.token_bytes(16)
        conn.execute(
            """
            UPDATE librarians
            SET password_salt = ?, password_hash = ?, is_default_password = 0
            WHERE librarian_id = ?
            """,
            (salt.hex(), _password_hash(new_password, salt), librarian_id),
        )
