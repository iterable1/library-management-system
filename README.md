# Library Management System

A desktop library-management application built with Python, Tkinter, and SQLite. It manages individual book copies, members, circulation, reservations, librarian accounts, and basic library analytics.

## Features

- Add, edit, search, and remove books and members.
- Give each physical book copy its own auto-incrementing `book_id`; copies of the same edition share an ISBN.
- Search the catalogue and see whether each copy is available or borrowed.
- Issue, return, and renew books; review borrowing history and overdue loans.
- Apply a 14-day loan period, a five-book active borrowing limit, one renewal, and a fine of 1.00 per overdue day.
- Reserve borrowed copies, maintain a reservation queue, and prevent a copy from being issued to someone other than the member whose reservation is ready.
- Sign in as a librarian, manage librarian accounts as an administrator, assign per-section permissions, and change passwords.
- View a dashboard with catalogue and circulation summaries.

## Requirements

- Python 3 with Tkinter available.
- SQLite is included with Python through the standard-library `sqlite3` module.

The project has no third-party Python dependencies, so `requirements.txt` and a dependency-install `.bat` file are not needed. On Windows, install Python with the Tcl/Tk support enabled.

## Run on Windows

Open Command Prompt or PowerShell in the project folder and run:

```text
py main.py
```

You can also start the package directly:

```text
py -m library_app
```

The app initializes the SQLite schema on startup. If the database is empty, it adds the starter catalogue and sample records. It does not clear an existing populated database.

## Project files

| File | Purpose |
|---|---|
| `main.py` | Root launcher retained for compatibility |
| `library_app/` | Python package containing the application |
| `library_app/ui.py` | Tkinter interface |
| `library_app/database.py` | SQLite schema, connection management, and demo data |
| `library_app/books.py` | Catalogue operations |
| `library_app/members.py` | Member registration and borrowing history |
| `library_app/borrowing.py` | Issuing, returning, renewing, and overdue-loan operations |
| `library_app/reservations.py` | Reservation queues |
| `library_app/fines.py` | Fine and overdue calculations |
| `library_app/authentication.py` | Login, password hashing, librarian accounts, and permissions |
| `library_app/analytics.py` | Library summary data |
| `library_app/database_setup.py` | Database setup entry point |
| `library.db` | Active application database, stored at the project root |

## Current database contents

The included `library.db` contains:

- 27 titles with four individually identified copies each (108 book records total).
- 60 sample members.
- 65 loan records: 35 active and 30 returned.
- 15 active reservations.
- The default administrator and seven librarian accounts with different permissions.

## Demo login accounts

These are credentials for the included local demo database. The staff passwords are randomly generated and stored as salted PBKDF2 hashes in SQLite; this README contains their plaintext copies. Change the default and staff passwords before using the app with real data. Do not publish or commit these demo credentials to a public repository.

| Username | Password | Name | Designation |
|---|---|---|---|
| `default` | `default` | Library Administrator | Administrator |
| `catalogue` | `nClRBE1RYHmb1VNE_O2o` | Cameron Brooks | Cataloguing Librarian |
| `circulation` | `2if6JAE7X-bbm_qXi0f7` | Morgan Hale | Circulation Librarian |
| `membership` | `uiFl3KIyB-U9uPs9NPZd` | Riley Chen | Membership Librarian |
| `reservations` | `_xsUjD3txzo5TJokpfVL` | Taylor Patel | Reservations Librarian |
| `reader-services` | `exRKUw_iFrzFN3J2jTx1` | Avery Smith | Reader Services Librarian |
| `analyst` | `xoqal-254ZzWw9LrH835` | Jordan Wright | Library Analyst |
| `assistant` | `d0ub0ac7g1715gfST2Iy` | Sam Rivera | Assistant Librarian |

The administrator has access to all sections. Staff accounts have distinct, limited permissions; the administrator can review and change them in the Administration section.

## Replacing the demo data

`database.replace_demo_data()` is a destructive, explicit reset operation. It deletes the current database rows, including librarian accounts, and inserts the demo dataset while preserving the database tables and indexes. It also creates a new set of random staff passwords and returns them to the caller.

Only run this when you intend to discard all current library data. From the project folder, you can run it and print the newly generated credentials with:

```text
py -c "from library_app import database; database.initialize(); print(database.replace_demo_data())"
```

The reset is not run automatically when the app starts. Back up `library.db` before using it.

## License

This project is licensed under the MIT License. See [LICENSE](./LICENSE) for the full license text.
