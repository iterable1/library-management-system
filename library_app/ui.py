"""Tkinter desktop interface for the library management system."""

from collections import Counter
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from . import (
    analytics,
    authentication,
    books,
    borrowing,
    database,
    members,
    reservations,
)


class LiveSearchPicker:
    def __init__(self, parent, query, id_key, label, duplicate_label, width=30):
        self.parent = parent
        self.query = query
        self.id_key = id_key
        self.label = label
        self.duplicate_label = duplicate_label
        self.selected_id = None
        self._rows_by_label = {}
        self._after_id = None

        self.frame = ttk.Frame(parent, style="App.TFrame")
        self.entry = ttk.Entry(self.frame, width=width)
        self.entry.pack(fill="x")
        self.entry.bind("<KeyRelease>", self._on_key_release)
        self.entry.bind("<Down>", self._focus_suggestions)
        self.entry.bind("<Return>", self._choose_keyboard)
        self.entry.bind("<Escape>", self._hide_suggestions)
        self.entry.bind("<FocusOut>", self._schedule_hide)

        self.results_frame = ttk.Frame(self.frame, style="Surface.TFrame")
        self.listbox = tk.Listbox(
            self.results_frame,
            height=5,
            activestyle="none",
            background="#fffefa",
            foreground="#243b32",
            selectbackground="#d6e8dc",
            selectforeground="#243b32",
            highlightbackground="#dce2d8",
            highlightthickness=1,
            relief="flat",
            font=("Segoe UI", 9),
        )
        scrollbar = ttk.Scrollbar(
            self.results_frame, orient="vertical", command=self.listbox.yview
        )
        self.listbox.configure(yscrollcommand=scrollbar.set)
        self.listbox.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.results_frame.columnconfigure(0, weight=1)
        self.results_frame.pack_forget()
        self.listbox.bind("<ButtonRelease-1>", self._choose_mouse)
        self.listbox.bind("<Return>", self._choose_keyboard)
        self.listbox.bind("<Escape>", self._hide_suggestions)
        self.listbox.bind("<FocusOut>", self._schedule_hide)

    def _on_key_release(self, event):
        if event.keysym in ("Up", "Down", "Left", "Right", "Return", "Escape", "Tab"):
            return
        self.selected_id = None
        if self._after_id is not None:
            self.parent.after_cancel(self._after_id)
        self._hide_suggestions()
        self._rows_by_label.clear()
        self.listbox.delete(0, tk.END)
        if not self.entry.get().strip():
            return
        self._after_id = self.parent.after(140, self._refresh_suggestions)

    def _refresh_suggestions(self):
        self._after_id = None
        query = self.entry.get().strip()
        try:
            rows = self.query(query) if query else []
        except sqlite3.Error as error:
            self._hide_suggestions()
            messagebox.showerror("Search", str(error), parent=self.parent.winfo_toplevel())
            return

        bases = [self.label(row) for row in rows]
        counts = Counter(bases)
        self._rows_by_label = {}
        self.listbox.delete(0, tk.END)
        for row, base in zip(rows, bases):
            display = base
            if counts[base] > 1:
                display = "{}  ·  {}".format(base, self.duplicate_label(row))
            self._rows_by_label[display] = row
            self.listbox.insert(tk.END, display)

        if not rows:
            self._hide_suggestions()
            return
        self.listbox.configure(height=min(len(rows), 5))
        self.results_frame.pack(fill="x", pady=(4, 0))

    def _focus_suggestions(self, event):
        if event.widget is not self.entry:
            return
        if self._rows_by_label:
            self.listbox.focus_set()
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(0)
            self.listbox.activate(0)
            return "break"

    def _choose_keyboard(self, event):
        if event.widget not in (self.entry, self.listbox):
            return
        if not self.listbox.curselection() and self.listbox.size():
            self.listbox.selection_set(0)
        self._choose_selected()
        return "break"

    def _choose_mouse(self, event):
        index = self.listbox.nearest(event.y)
        if index < 0:
            return
        self.listbox.selection_clear(0, tk.END)
        self.listbox.selection_set(index)
        self._choose_selected()

    def _choose_selected(self):
        selected = self.listbox.curselection()
        if not selected:
            return
        display = self.listbox.get(selected[0])
        row = self._rows_by_label.get(display)
        if row is None:
            return
        self.selected_id = row[self.id_key]
        self.entry.delete(0, tk.END)
        self.entry.insert(0, display)
        self._rows_by_label.clear()
        self.listbox.delete(0, tk.END)
        self._hide_suggestions()
        self.entry.focus_set()

    def _schedule_hide(self, event):
        if event.widget in (self.entry, self.listbox):
            self.parent.after(140, self._hide_if_focus_moved)

    def _hide_if_focus_moved(self):
        focus = self.parent.winfo_toplevel().focus_get()
        if focus not in (self.entry, self.listbox):
            self._hide_suggestions()

    def _hide_suggestions(self, event=None):
        if event is not None and event.widget not in (self.entry, self.listbox):
            return
        self.results_frame.pack_forget()
        return "break"

    def clear(self):
        if self._after_id is not None:
            self.parent.after_cancel(self._after_id)
            self._after_id = None
        self.selected_id = None
        self.entry.delete(0, tk.END)
        self._rows_by_label.clear()
        self.listbox.delete(0, tk.END)
        self._hide_suggestions()


class LibraryApp:
    def __init__(self, root, account, on_logout):
        self.root = root
        self.account = account
        self.on_logout = on_logout
        self.root.title("Library Management System")
        self.root.geometry("1180x760")
        self.root.minsize(900, 600)
        self._configure_styles(root)

        header = ttk.Frame(root, style="Header.TFrame")
        header.pack(fill="x")
        header_content = ttk.Frame(header, style="Header.TFrame")
        header_content.pack(fill="x", padx=24, pady=16)
        ttk.Label(header_content, text="L", style="Header.Mark.TLabel").pack(side="left")
        brand = ttk.Frame(header_content, style="Header.TFrame")
        brand.pack(side="left", padx=(12, 0))
        ttk.Label(
            brand, text=account["full_name"], style="Header.Title.TLabel"
        ).pack(anchor="w")
        ttk.Label(
            brand,
            text=account["designation"],
            style="Header.Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 0))
        header_actions = ttk.Frame(header_content, style="Header.TFrame")
        header_actions.pack(side="right", padx=(8, 0))
        ttk.Button(
            header_actions,
            text="Change password",
            style="Header.Action.TButton",
            command=self._change_password,
        ).pack(side="left", padx=(0, 7))
        ttk.Button(
            header_actions,
            text="Log out",
            style="Header.Action.TButton",
            command=self.on_logout,
        ).pack(side="left")

        content = ttk.Frame(root, style="App.TFrame")
        content.pack(fill="both", expand=True, padx=18, pady=(14, 8))
        self.tabs = ttk.Notebook(content)
        self.tabs.pack(fill="both", expand=True)
        self.book_tree = None
        self.member_tree = None
        self.loan_tree = None
        self.reservation_tree = None
        self.metric_vars = {}

        if self._can("books.view"):
            self._build_books_tab()
        if self._can("members.view"):
            self._build_members_tab()
        if self._can("borrowing.view"):
            self._build_loans_tab()
        if self._can("reservations.view"):
            self._build_reservations_tab()
        if self._can("analytics.view"):
            self._build_analytics_tab()
        if account["is_admin"]:
            self._build_admin_tab()
        if not self.tabs.tabs():
            no_access = ttk.Frame(self.tabs)
            self.tabs.add(no_access, text="Access")
            self._page_header(
                no_access,
                "No sections assigned",
                "Ask an administrator to grant access to the library sections you need.",
            )

        footer = ttk.Frame(root, style="Footer.TFrame")
        footer.pack(fill="x", side="bottom")
        ttk.Label(
            footer,
            text="●",
            style="Footer.Dot.TLabel",
        ).pack(side="left", padx=(20, 7), pady=9)
        ttk.Label(
            footer,
            text="Ready  ·  Your library data is stored locally",
            style="Footer.TLabel",
        ).pack(side="left", pady=9)
        self.refresh_all()

    @staticmethod
    def _configure_styles(root):
        style = ttk.Style(root)
        style.theme_use("clam")

        background = "#f3f4ee"
        surface = "#fffefa"
        ink = "#243b32"
        muted = "#718078"
        green = "#28634d"
        border = "#dce2d8"

        root.configure(background=background)
        style.configure(".", font=("Segoe UI", 10), foreground=ink)
        style.configure("App.TFrame", background=background)
        style.configure("Surface.TFrame", background=surface)
        style.configure("Toolbar.TFrame", background=background)
        style.configure("Header.TFrame", background="#203d34")
        style.configure(
            "Header.Mark.TLabel",
            background="#dcebe0",
            foreground="#203d34",
            font=("Segoe UI", 17, "bold"),
            anchor="center",
            padding=(11, 6),
        )
        style.configure(
            "Header.Title.TLabel",
            background="#203d34",
            foreground="#fffefa",
            font=("Segoe UI", 17, "bold"),
        )
        style.configure(
            "Header.Subtitle.TLabel",
            background="#203d34",
            foreground="#c6d6cc",
            font=("Segoe UI", 9),
        )
        style.configure(
            "Header.Meta.TLabel",
            background="#203d34",
            foreground="#c6d6cc",
            font=("Segoe UI", 8, "bold"),
        )
        style.configure(
            "Header.Action.TButton",
            background="#315348",
            foreground="#ffffff",
            padding=(10, 7),
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
        )
        style.map("Header.Action.TButton", background=[("active", "#42685b")])
        style.configure("Footer.TFrame", background="#e8ece5")
        style.configure(
            "Footer.TLabel",
            background="#e8ece5",
            foreground=muted,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Footer.Dot.TLabel",
            background="#e8ece5",
            foreground=green,
            font=("Segoe UI", 9),
        )
        style.configure("PageTitle.TLabel", background=background, foreground=ink,
                        font=("Segoe UI", 20, "bold"))
        style.configure("PageHint.TLabel", background=background, foreground=muted,
                        font=("Segoe UI", 10))
        style.configure(
            "Field.TLabel",
            background=surface,
            foreground="#68776e",
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "TNotebook",
            background=background,
            borderwidth=0,
            tabmargins=(0, 0, 0, 0),
        )
        style.configure(
            "TNotebook.Tab",
            background="#e8ece5",
            foreground="#53645b",
            padding=(17, 10),
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", surface), ("active", "#dce5dc")],
            foreground=[("selected", green), ("active", ink)],
        )
        style.configure(
            "TButton",
            background="#e3e9e1",
            foreground=ink,
            padding=(12, 8),
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
        )
        style.map("TButton", background=[("active", "#d3ddd2"), ("disabled", "#edf0eb")])
        style.configure(
            "Primary.TButton",
            background=green,
            foreground="#ffffff",
            padding=(14, 8),
            borderwidth=0,
        )
        style.map(
            "Primary.TButton",
            background=[("active", "#1e4f3d"), ("disabled", "#a9b9af")],
            foreground=[("disabled", "#f4f5f2")],
        )
        style.configure(
            "Danger.TButton",
            background="#f2e3df",
            foreground="#8d493e",
            padding=(12, 8),
            borderwidth=0,
        )
        style.map("Danger.TButton", background=[("active", "#ead2cc")])
        style.configure(
            "TEntry",
            fieldbackground=surface,
            foreground=ink,
            insertcolor=ink,
            padding=(9, 8),
            bordercolor=border,
            lightcolor=border,
            darkcolor=border,
        )
        style.configure(
            "TLabelframe",
            background=surface,
            bordercolor=border,
            relief="solid",
            borderwidth=1,
            padding=(12, 8),
        )
        style.configure(
            "TLabelframe.Label",
            background=surface,
            foreground=green,
            font=("Segoe UI", 10, "bold"),
        )
        style.configure(
            "Metric.TLabelframe",
            background=surface,
            bordercolor=border,
            relief="solid",
            borderwidth=1,
            padding=(16, 11),
        )
        style.configure(
            "Metric.TLabelframe.Label",
            background=surface,
            foreground=muted,
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "Metric.Value.TLabel",
            background=surface,
            foreground=green,
            font=("Segoe UI", 23, "bold"),
        )
        style.configure(
            "Metric.Detail.TLabel",
            background=surface,
            foreground=muted,
            font=("Segoe UI", 9),
        )
        style.configure(
            "OverviewBody.TLabel",
            background=surface,
            foreground=ink,
            font=("Segoe UI", 10),
        )
        style.configure("TLabel", background=background, foreground=ink)
        style.configure(
            "Treeview",
            background=surface,
            fieldbackground=surface,
            foreground=ink,
            rowheight=31,
            font=("Segoe UI", 9),
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background="#e8ece5",
            foreground="#4d5e54",
            font=("Segoe UI", 9, "bold"),
            padding=(9, 9),
            borderwidth=0,
        )
        style.map(
            "Treeview",
            background=[("selected", "#d6e8dc")],
            foreground=[("selected", ink)],
        )
        style.configure("Vertical.TScrollbar", background="#e3e9e1", troughcolor=background)
        style.configure("Horizontal.TScrollbar", background="#e3e9e1", troughcolor=background)

    @staticmethod
    def _page_header(parent, title, subtitle):
        header = ttk.Frame(parent, style="App.TFrame")
        header.pack(fill="x", padx=18, pady=(18, 8))
        ttk.Label(header, text=title, style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(header, text=subtitle, style="PageHint.TLabel").pack(anchor="w", pady=(3, 0))

    def _can(self, permission):
        return authentication.has_permission(self.account, permission)

    def _require_permission(self, permission):
        if not self._can(permission):
            raise PermissionError("Your account does not have permission for this action.")

    def _tree(self, parent, columns, headings, widths=None):
        frame = ttk.Frame(parent, style="App.TFrame")
        frame.pack(fill="both", expand=True, padx=12, pady=(5, 12))
        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        widths = widths or {}
        for column, heading in zip(columns, headings):
            tree.heading(column, text=heading)
            tree.column(column, width=widths.get(column, 120), anchor="w")
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        tree.tag_configure("stripe", background="#f5f7f2")
        tree.tag_configure("available", foreground="#28714f")
        tree.tag_configure("borrowed", foreground="#a15b32")
        tree.tag_configure("ready", foreground="#28714f")
        tree.tag_configure("waiting", foreground="#8a6c38")
        return tree

    @staticmethod
    def _fill_tree(tree, rows):
        tree.delete(*tree.get_children())
        for index, row in enumerate(rows):
            tags = ["stripe"] if index % 2 else []
            normalized = {str(value).lower() for value in row}
            for state in ("available", "borrowed", "ready", "waiting"):
                if state in normalized:
                    tags.append(state)
            tree.insert("", "end", values=row, tags=tuple(tags))

    @staticmethod
    def _selected_id(tree):
        selected = tree.selection()
        if not selected:
            raise ValueError("Select a record first.")
        return int(tree.item(selected[0], "values")[0])

    @staticmethod
    def _id(value, label):
        try:
            return int(value.strip())
        except (AttributeError, ValueError):
            raise ValueError("{} must be a numeric ID.".format(label))

    def _run(self, action):
        try:
            action()
        except (ValueError, PermissionError, sqlite3.Error) as error:
            messagebox.showerror("Library", str(error), parent=self.root)

    def _change_password(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Change password")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.configure(background="#f3f4ee")

        card = ttk.LabelFrame(dialog, text="Update your password")
        card.pack(fill="both", expand=True, padx=18, pady=18)
        fields = {}
        for row, (key, label) in enumerate((
            ("current", "Current password"),
            ("new", "New password"),
            ("confirm", "Confirm new password"),
        )):
            ttk.Label(card, text=label, style="Field.TLabel").grid(
                row=row * 2, column=0, sticky="w", padx=8, pady=(7, 3)
            )
            entry = ttk.Entry(card, show="•", width=34)
            entry.grid(row=row * 2 + 1, column=0, sticky="ew", padx=8, pady=(0, 5))
            fields[key] = entry
        ttk.Label(
            card,
            text="Use at least 8 characters.",
            style="PageHint.TLabel",
        ).grid(row=6, column=0, sticky="w", padx=8, pady=(2, 8))

        def save_password():
            new_password = fields["new"].get()
            if new_password != fields["confirm"].get():
                messagebox.showerror("Password", "The new passwords do not match.", parent=dialog)
                return
            try:
                authentication.change_password(
                    self.account["librarian_id"],
                    fields["current"].get(),
                    new_password,
                )
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Password", str(error), parent=dialog)
                return
            messagebox.showinfo("Password", "Your password has been updated.", parent=dialog)
            dialog.destroy()

        ttk.Button(
            card, text="Save password", style="Primary.TButton", command=save_password
        ).grid(row=7, column=0, sticky="e", padx=8, pady=(2, 8))

    def _build_books_tab(self):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text="Books")
        self._page_header(tab, "Catalogue", "Browse, search and maintain every individual copy.")
        if self._can("books.manage"):
            form = ttk.LabelFrame(tab, text="Book details")
            form.pack(fill="x", padx=16, pady=(4, 0))
            self.book_fields = {}
            labels = (("title", "Title"), ("author", "Author"),
                      ("isbn", "ISBN"), ("genre", "Genre"))
            for index, (key, label) in enumerate(labels):
                ttk.Label(form, text=label, style="Field.TLabel").grid(
                    row=0, column=index, padx=7, pady=(5, 6), sticky="w"
                )
                field = ttk.Entry(form, width=24)
                field.grid(row=1, column=index, padx=7, pady=(0, 7), sticky="ew")
                form.columnconfigure(index, weight=1)
                self.book_fields[key] = field

        actions = ttk.Frame(tab, style="Toolbar.TFrame")
        actions.pack(fill="x", padx=16, pady=(10, 4))
        if self._can("books.manage"):
            ttk.Button(actions, text="Add book", style="Primary.TButton",
                       command=lambda: self._run(self._add_book)).pack(side="left", padx=(0, 5))
            ttk.Button(actions, text="Update selected",
                       command=lambda: self._run(self._update_book)).pack(side="left", padx=5)
            ttk.Button(actions, text="Remove selected", style="Danger.TButton",
                       command=lambda: self._run(self._remove_book)).pack(side="left", padx=5)
            ttk.Button(actions, text="Clear fields",
                       command=self._clear_book_fields).pack(side="left", padx=5)
        self.book_search = tk.StringVar()
        ttk.Label(actions, text="Search").pack(side="left", padx=(18, 4))
        search = ttk.Entry(actions, textvariable=self.book_search, width=25)
        search.pack(side="left")
        ttk.Button(actions, text="Search", command=self.refresh_books).pack(side="left", padx=5)
        ttk.Button(actions, text="Show all",
                   command=self._show_all_books).pack(side="left", padx=3)

        self.book_tree = self._tree(
            tab,
            ("id", "title", "author", "isbn", "genre", "availability"),
            ("Book ID", "Title", "Author", "ISBN", "Genre", "Availability"),
            {"id": 75, "title": 230, "author": 180, "isbn": 130, "genre": 130},
        )
        if self._can("books.manage"):
            self.book_tree.bind("<<TreeviewSelect>>", self._select_book)

    def _book_values(self):
        return [self.book_fields[key].get() for key in ("title", "author", "isbn", "genre")]

    def _add_book(self):
        self._require_permission("books.manage")
        book_id = books.add_book(*self._book_values())
        self._clear_book_fields()
        self.refresh_books()
        messagebox.showinfo("Book added", "Book ID: {}".format(book_id), parent=self.root)

    def _update_book(self):
        self._require_permission("books.manage")
        book_id = self._selected_id(self.book_tree)
        books.update_book(book_id, *self._book_values())
        self.refresh_all()

    def _remove_book(self):
        self._require_permission("books.manage")
        book_id = self._selected_id(self.book_tree)
        if messagebox.askyesno("Remove book", "Remove book ID {} from the catalogue?".format(book_id),
                               parent=self.root):
            books.remove_book(book_id)
            self.refresh_all()

    def _clear_book_fields(self):
        self._require_permission("books.manage")
        for field in self.book_fields.values():
            field.delete(0, "end")

    def _select_book(self, event):
        self._require_permission("books.manage")
        tree = event.widget
        selected = tree.selection()
        if not selected:
            return
        values = tree.item(selected[0], "values")
        for key, value in zip(("title", "author", "isbn", "genre"), values[1:5]):
            self.book_fields[key].delete(0, "end")
            self.book_fields[key].insert(0, value)

    def refresh_books(self):
        self._require_permission("books.view")
        rows = books.list_books(self.book_search.get())
        self._fill_tree(
            self.book_tree,
            [(r["book_id"], r["title"], r["author"], r["isbn"], r["genre"], r["availability"])
             for r in rows],
        )

    def _show_all_books(self):
        self._require_permission("books.view")
        self.book_search.set("")
        self.refresh_books()

    def _build_members_tab(self):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text="Members")
        self._page_header(tab, "Members", "Keep reader details close and see their borrowing history.")
        if self._can("members.manage"):
            form = ttk.LabelFrame(tab, text="Member registration")
            form.pack(fill="x", padx=16, pady=(4, 0))
            self.member_fields = {}
            for index, (key, label) in enumerate((("name", "Name"), ("email", "Email"), ("phone", "Phone"))):
                ttk.Label(form, text=label, style="Field.TLabel").grid(
                    row=0, column=index, padx=7, pady=(5, 6), sticky="w"
                )
                field = ttk.Entry(form, width=30)
                field.grid(row=1, column=index, padx=7, pady=(0, 7), sticky="ew")
                form.columnconfigure(index, weight=1)
                self.member_fields[key] = field
        actions = ttk.Frame(tab, style="Toolbar.TFrame")
        actions.pack(fill="x", padx=16, pady=(10, 4))
        if self._can("members.manage"):
            ttk.Button(actions, text="Register member", style="Primary.TButton",
                       command=lambda: self._run(self._add_member)).pack(side="left", padx=(0, 5))
            ttk.Button(actions, text="Remove selected", style="Danger.TButton",
                       command=lambda: self._run(self._remove_member)).pack(side="left", padx=5)
        ttk.Button(actions, text="Borrowing history",
                   command=lambda: self._run(self._show_history)).pack(side="left", padx=5)
        self.member_search = tk.StringVar()
        ttk.Label(actions, text="Search").pack(side="left", padx=(18, 4))
        search = ttk.Entry(actions, textvariable=self.member_search, width=28)
        search.pack(side="left")
        ttk.Button(actions, text="Search", command=self.refresh_members).pack(side="left", padx=5)
        ttk.Button(actions, text="Show all",
                   command=self._show_all_members).pack(side="left", padx=3)
        self.member_tree = self._tree(
            tab, ("id", "name", "email", "phone", "joined"),
            ("Member ID", "Name", "Email", "Phone", "Joined"),
            {"id": 90, "name": 210, "email": 240, "phone": 150, "joined": 150},
        )

    def _add_member(self):
        self._require_permission("members.manage")
        fields = self.member_fields
        member_id = members.add_member(
            fields["name"].get(), fields["email"].get(), fields["phone"].get()
        )
        for field in fields.values():
            field.delete(0, "end")
        self.refresh_members()
        messagebox.showinfo("Member registered", "Member ID: {}".format(member_id), parent=self.root)

    def _remove_member(self):
        self._require_permission("members.manage")
        member_id = self._selected_id(self.member_tree)
        if messagebox.askyesno("Remove member", "Deactivate member ID {}?".format(member_id),
                               parent=self.root):
            members.remove_member(member_id)
            self.refresh_all()

    def _show_history(self):
        self._require_permission("members.view")
        member_id = self._selected_id(self.member_tree)
        history = members.borrowing_history(member_id)
        if not history:
            text = "No borrowing history."
        else:
            text = "\n".join(
                "Loan #{loan_id} | Book #{book_id} {title} | {borrowed_at} to {due_at} | {status}".format(
                    status=("Returned " + row["returned_at"] if row["returned_at"] else "Still borrowed"),
                    **row,
                )
                for row in history
            )
        messagebox.showinfo("Member borrowing history", text, parent=self.root)

    def refresh_members(self):
        self._require_permission("members.view")
        rows = members.list_members(self.member_search.get())
        self._fill_tree(
            self.member_tree,
            [(r["member_id"], r["name"], r["email"], r["phone"], r["joined_at"]) for r in rows],
        )

    def _show_all_members(self):
        self._require_permission("members.view")
        self.member_search.set("")
        self.refresh_members()

    def _build_loans_tab(self):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text="Borrowing")
        self._page_header(tab, "Circulation", "Issue, renew and return books; keep overdue loans in view.")
        if self._can("borrowing.manage"):
            form = ttk.LabelFrame(tab, text="Issue a book")
            form.pack(fill="x", padx=16, pady=(4, 0))
            ttk.Label(form, text="Available book · type to search", style="Field.TLabel").grid(
                row=0, column=0, padx=7, pady=5, sticky="w"
            )
            self.loan_book_picker = LiveSearchPicker(
                form,
                lambda query: [
                    row for row in books.list_books(query)
                    if row["availability"] == "Available"
                ],
                "book_id",
                lambda row: "{} (Book ID {}) — {}".format(
                    row["title"], row["book_id"], row["author"]
                ),
                lambda row: "copy #{}".format(row["book_id"]),
                width=34,
            )
            self.loan_book_picker.frame.grid(
                row=1, column=0, padx=7, pady=(0, 7), sticky="ew"
            )
            ttk.Label(form, text="Member · type to search", style="Field.TLabel").grid(
                row=0, column=1, padx=7, pady=5, sticky="w"
            )
            self.loan_member_picker = LiveSearchPicker(
                form,
                members.list_members,
                "member_id",
                lambda row: "{} — {}".format(
                    row["name"], row["email"] or row["phone"] or "Member"
                ),
                lambda row: "member #{}".format(row["member_id"]),
                width=34,
            )
            self.loan_member_picker.frame.grid(
                row=1, column=1, padx=7, pady=(0, 7), sticky="ew"
            )
            form.columnconfigure(0, weight=1)
            form.columnconfigure(1, weight=1)
            ttk.Button(form, text="Issue book", style="Primary.TButton",
                       command=lambda: self._run(self._issue_book)).grid(
                row=1, column=2, padx=10, pady=(0, 7), sticky="s"
            )
            ttk.Label(form, text="14-day loan  ·  Up to 5 books per member",
                      style="Field.TLabel").grid(
                row=1, column=3, padx=10, pady=(0, 7), sticky="s"
            )
        actions = ttk.Frame(tab, style="Toolbar.TFrame")
        actions.pack(fill="x", padx=16, pady=(10, 4))
        if self._can("borrowing.manage"):
            ttk.Button(actions, text="Return selected", style="Primary.TButton",
                       command=lambda: self._run(self._return_book)).pack(side="left", padx=(0, 5))
            ttk.Button(actions, text="Renew selected",
                       command=lambda: self._run(self._renew_loan)).pack(side="left", padx=5)
        ttk.Button(actions, text="Show overdue", style="Danger.TButton",
                   command=lambda: self._run(self._show_overdue)).pack(side="left", padx=5)
        ttk.Button(actions, text="Refresh", command=self.refresh_loans).pack(side="left", padx=5)
        self.loan_tree = self._tree(
            tab,
            ("loan", "title", "name", "borrowed", "due", "returned", "renewals"),
            ("Loan ID", "Book", "Borrower", "Borrowed", "Due", "Returned", "Renewals"),
            {"loan": 75, "title": 250, "name": 200, "borrowed": 110,
             "due": 110, "returned": 110, "renewals": 85},
        )

    def _issue_book(self):
        self._require_permission("borrowing.manage")
        book_id = self.loan_book_picker.selected_id
        member_id = self.loan_member_picker.selected_id
        if book_id is None:
            raise ValueError("Choose an available book from the suggestions.")
        if member_id is None:
            raise ValueError("Choose a member from the suggestions.")
        loan_id = borrowing.issue_book(book_id, member_id)
        self.loan_book_picker.clear()
        self.loan_member_picker.clear()
        self.refresh_all()
        messagebox.showinfo("Book issued", "Loan ID: {}".format(loan_id), parent=self.root)

    def _return_book(self):
        self._require_permission("borrowing.manage")
        loan_id = self._selected_id(self.loan_tree)
        fine = borrowing.return_book(loan_id)
        self.refresh_all()
        messagebox.showinfo("Book returned", "Overdue fine: {:.2f}".format(fine), parent=self.root)

    def _renew_loan(self):
        self._require_permission("borrowing.manage")
        loan_id = self._selected_id(self.loan_tree)
        due_at = borrowing.renew_loan(loan_id)
        self.refresh_loans()
        messagebox.showinfo("Loan renewed", "New due date: {}".format(due_at), parent=self.root)

    def _show_overdue(self):
        self._require_permission("borrowing.view")
        overdue = borrowing.overdue_loans()
        if not overdue:
            messagebox.showinfo("Overdue books", "There are no overdue books.", parent=self.root)
            return
        lines = [
            "Loan #{loan_id} | {title} | {member_name} | {overdue_days} days | Fine {fine:.2f}".format(**row)
            for row in overdue
        ]
        messagebox.showwarning("Overdue books", "\n".join(lines), parent=self.root)

    def refresh_loans(self):
        self._require_permission("borrowing.view")
        rows = borrowing.list_loans(include_returned=True)
        self._fill_tree(
            self.loan_tree,
            [(r["loan_id"], "{} (Book ID {})".format(r["title"], r["book_id"]),
              r["member_name"], r["borrowed_at"], r["due_at"],
              r["returned_at"] or "", r["renewals"])
             for r in rows],
        )

    def _build_reservations_tab(self):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text="Reservations")
        self._page_header(tab, "Reservations", "Queue a reader for a copy that is currently checked out.")
        if self._can("reservations.manage"):
            form = ttk.LabelFrame(tab, text="Reserve a borrowed book")
            form.pack(fill="x", padx=16, pady=(4, 0))
            ttk.Label(form, text="Borrowed book · type to search", style="Field.TLabel").grid(
                row=0, column=0, padx=7, pady=5, sticky="w"
            )
            self.res_book_picker = LiveSearchPicker(
                form,
                lambda query: [
                    row for row in books.list_books(query)
                    if row["availability"] == "Borrowed"
                ],
                "book_id",
                lambda row: "{} (Book ID {}) — {}".format(
                    row["title"], row["book_id"], row["author"]
                ),
                lambda row: "copy #{}".format(row["book_id"]),
                width=34,
            )
            self.res_book_picker.frame.grid(
                row=1, column=0, padx=7, pady=(0, 7), sticky="ew"
            )
            ttk.Label(form, text="Member · type to search", style="Field.TLabel").grid(
                row=0, column=1, padx=7, pady=5, sticky="w"
            )
            self.res_member_picker = LiveSearchPicker(
                form,
                members.list_members,
                "member_id",
                lambda row: "{} — {}".format(
                    row["name"], row["email"] or row["phone"] or "Member"
                ),
                lambda row: "member #{}".format(row["member_id"]),
                width=34,
            )
            self.res_member_picker.frame.grid(
                row=1, column=1, padx=7, pady=(0, 7), sticky="ew"
            )
            form.columnconfigure(0, weight=1)
            form.columnconfigure(1, weight=1)
            ttk.Button(form, text="Place reservation", style="Primary.TButton",
                       command=lambda: self._run(self._reserve_book)).grid(
                row=1, column=2, padx=10, pady=(0, 7), sticky="s"
            )
        actions = ttk.Frame(tab, style="Toolbar.TFrame")
        actions.pack(fill="x", padx=16, pady=(10, 4))
        if self._can("reservations.manage"):
            ttk.Button(actions, text="Cancel selected", style="Danger.TButton",
                       command=lambda: self._run(self._cancel_reservation)).pack(side="left", padx=(0, 5))
        ttk.Button(actions, text="Refresh",
                   command=self.refresh_reservations).pack(side="left", padx=5)
        self.reservation_tree = self._tree(
            tab, ("id", "book", "member", "created", "status"),
            ("Reservation ID", "Book", "Member", "Placed", "Status"),
            {"id": 115, "book": 330, "member": 220, "created": 130, "status": 110},
        )

    def _reserve_book(self):
        self._require_permission("reservations.manage")
        book_id = self.res_book_picker.selected_id
        member_id = self.res_member_picker.selected_id
        if book_id is None:
            raise ValueError("Choose a borrowed book from the suggestions.")
        if member_id is None:
            raise ValueError("Choose a member from the suggestions.")
        reservation_id = reservations.reserve_book(book_id, member_id)
        self.res_book_picker.clear()
        self.res_member_picker.clear()
        self.refresh_reservations()
        messagebox.showinfo(
            "Reservation placed", "Reservation ID: {}".format(reservation_id), parent=self.root
        )

    def _cancel_reservation(self):
        self._require_permission("reservations.manage")
        reservation_id = self._selected_id(self.reservation_tree)
        reservations.cancel_reservation(reservation_id)
        self.refresh_reservations()

    def refresh_reservations(self):
        self._require_permission("reservations.view")
        rows = reservations.list_reservations()
        self._fill_tree(
            self.reservation_tree,
            [(r["reservation_id"], "{} (Book ID {})".format(r["title"], r["book_id"]),
              r["member_name"], r["created_at"], r["status"])
             for r in rows],
        )

    def _build_admin_tab(self):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text="Administration")
        self._page_header(
            tab,
            "Librarian accounts",
            "Create staff accounts and grant access to the sections they need.",
        )

        form = ttk.LabelFrame(tab, text="Account details")
        form.pack(fill="x", padx=16, pady=(4, 8))
        self.admin_fields = {}
        field_specs = (
            ("username", "Username"),
            ("name", "Librarian name"),
            ("designation", "Designation"),
            ("password", "Password (new or reset)"),
        )
        for index, (key, label) in enumerate(field_specs):
            column = index % 2
            row = (index // 2) * 2
            ttk.Label(form, text=label, style="Field.TLabel").grid(
                row=row, column=column, padx=7, pady=(5, 4), sticky="w"
            )
            entry = ttk.Entry(form, width=30, show="•" if key == "password" else "")
            entry.grid(row=row + 1, column=column, padx=7, pady=(0, 7), sticky="ew")
            form.columnconfigure(column, weight=1)
            self.admin_fields[key] = entry

        permissions_frame = ttk.LabelFrame(tab, text="Section permissions")
        permissions_frame.pack(fill="x", padx=16, pady=(0, 8))
        groups = (
            ("Catalogue", ("books.view", "books.manage")),
            ("Members", ("members.view", "members.manage")),
            ("Borrowing", ("borrowing.view", "borrowing.manage")),
            ("Reservations", ("reservations.view", "reservations.manage")),
            ("Overview", ("analytics.view",)),
        )
        self.permission_vars = {}
        for index, (group_name, permission_keys) in enumerate(groups):
            group = ttk.LabelFrame(permissions_frame, text=group_name)
            group.grid(
                row=index // 3,
                column=index % 3,
                sticky="nsew",
                padx=5,
                pady=5,
            )
            permissions_frame.columnconfigure(index % 3, weight=1)
            for row, permission in enumerate(permission_keys):
                variable = tk.BooleanVar(value=False)
                self.permission_vars[permission] = variable
                ttk.Checkbutton(
                    group,
                    text=authentication.PERMISSIONS[permission],
                    variable=variable,
                ).grid(row=row, column=0, sticky="w", padx=5, pady=3)
        for column in range(3):
            permissions_frame.columnconfigure(column, weight=1)

        actions = ttk.Frame(tab, style="Toolbar.TFrame")
        actions.pack(fill="x", padx=16, pady=(0, 4))
        ttk.Button(
            actions,
            text="Add librarian",
            style="Primary.TButton",
            command=lambda: self._run(self._add_librarian),
        ).pack(side="left", padx=(0, 5))
        ttk.Button(
            actions,
            text="Save account / permissions",
            command=lambda: self._run(self._update_librarian),
        ).pack(side="left", padx=5)
        ttk.Button(
            actions,
            text="Remove selected",
            style="Danger.TButton",
            command=lambda: self._run(self._remove_librarian),
        ).pack(side="left", padx=5)
        ttk.Button(
            actions,
            text="Clear",
            command=self._clear_librarian_fields,
        ).pack(side="left", padx=5)

        self.librarian_tree = self._tree(
            tab,
            ("id", "username", "name", "designation", "access"),
            ("Account ID", "Username", "Name", "Designation", "Granted access"),
            {"id": 80, "username": 130, "name": 190, "designation": 160, "access": 330},
        )
        self.librarian_tree.bind("<<TreeviewSelect>>", self._select_librarian)
        self.refresh_librarians()

    def _selected_permissions(self):
        return [
            permission
            for permission, variable in self.permission_vars.items()
            if variable.get()
        ]

    def _add_librarian(self):
        self._require_permission("admin.manage")
        fields = self.admin_fields
        account_id = authentication.create_librarian(
            self.account["librarian_id"],
            fields["username"].get(),
            fields["password"].get(),
            fields["name"].get(),
            fields["designation"].get(),
            self._selected_permissions(),
        )
        self.refresh_librarians()
        self._clear_librarian_fields()
        messagebox.showinfo(
            "Librarian created",
            "Account ID: {}".format(account_id),
            parent=self.root,
        )

    def _update_librarian(self):
        self._require_permission("admin.manage")
        account_id = self._selected_id(self.librarian_tree)
        fields = self.admin_fields
        authentication.update_librarian(
            self.account["librarian_id"],
            account_id,
            fields["name"].get(),
            fields["designation"].get(),
            self._selected_permissions(),
            fields["password"].get(),
        )
        self.refresh_librarians()
        self._clear_librarian_fields()

    def _remove_librarian(self):
        self._require_permission("admin.manage")
        account_id = self._selected_id(self.librarian_tree)
        if messagebox.askyesno(
            "Remove librarian",
            "Permanently remove account ID {}?".format(account_id),
            parent=self.root,
        ):
            authentication.remove_librarian(
                self.account["librarian_id"], account_id
            )
            self.refresh_librarians()
            self._clear_librarian_fields()

    def _clear_librarian_fields(self):
        self.admin_fields["username"].configure(state="normal")
        for field in self.admin_fields.values():
            field.delete(0, "end")
        for variable in self.permission_vars.values():
            variable.set(False)
        self.librarian_tree.selection_remove(self.librarian_tree.selection())

    def _select_librarian(self, event):
        self._require_permission("admin.manage")
        selected = event.widget.selection()
        if not selected:
            return
        account_id = int(event.widget.item(selected[0], "values")[0])
        account = next(
            item for item in authentication.list_librarians(
                self.account["librarian_id"]
            )
            if item["librarian_id"] == account_id
        )
        for key, value in (
            ("username", account["username"]),
            ("name", account["full_name"]),
            ("designation", account["designation"]),
        ):
            field = self.admin_fields[key]
            field.configure(state="normal")
            field.delete(0, "end")
            field.insert(0, value)
        self.admin_fields["username"].configure(state="readonly")
        self.admin_fields["password"].delete(0, "end")
        for permission, variable in self.permission_vars.items():
            variable.set(permission in account["permissions"])

    def refresh_librarians(self):
        self._require_permission("admin.manage")
        rows = authentication.list_librarians(self.account["librarian_id"])
        labels = authentication.PERMISSIONS
        self._fill_tree(
            self.librarian_tree,
            [
                (
                    row["librarian_id"],
                    row["username"],
                    row["full_name"],
                    row["designation"],
                    ", ".join(labels[item] for item in row["permissions"])
                    or "No sections",
                )
                for row in rows
            ],
        )

    def _build_analytics_tab(self):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text="Overview")
        self._page_header(tab, "At a glance", "A quick pulse on the collection and today's circulation.")
        cards = ttk.Frame(tab, style="App.TFrame")
        cards.pack(fill="x", padx=12, pady=(8, 14))
        self.metric_vars = {}
        metrics = (
            ("books", "CATALOGUE"),
            ("available", "AVAILABLE"),
            ("members", "ACTIVE MEMBERS"),
            ("active_loans", "ON LOAN"),
        )
        for column, (key, title) in enumerate(metrics):
            cards.columnconfigure(column, weight=1)
            card = ttk.LabelFrame(cards, text=title, style="Metric.TLabelframe")
            card.grid(row=0, column=column, sticky="nsew", padx=5)
            value = tk.StringVar(value="0")
            self.metric_vars[key] = value
            ttk.Label(card, textvariable=value, style="Metric.Value.TLabel").pack(
                anchor="w", pady=(1, 3)
            )
            descriptions = {
                "books": "individual copies",
                "available": "ready to borrow",
                "members": "registered readers",
                "active_loans": "currently checked out",
            }
            ttk.Label(
                card, text=descriptions[key], style="Metric.Detail.TLabel"
            ).pack(anchor="w")

        detail = ttk.LabelFrame(tab, text="Circulation snapshot")
        detail.pack(fill="x", padx=17, pady=(0, 10))
        self.stats = tk.StringVar()
        ttk.Label(
            detail,
            textvariable=self.stats,
            justify="left",
            style="OverviewBody.TLabel",
        ).pack(anchor="w", padx=10, pady=9
        )
        ttk.Button(tab, text="Refresh overview", command=self.refresh_analytics).pack(
            anchor="w", padx=18, pady=4
        )

    def refresh_analytics(self):
        self._require_permission("analytics.view")
        data = analytics.summary()
        for key, value in self.metric_vars.items():
            value.set(str(data[key]))
        overdue = borrowing.overdue_loans()
        total_fines = sum(item["fine"] for item in overdue)
        self.stats.set(
            "{borrowed} copies currently borrowed  ·  {returned_loans} completed loans\n"
            "{overdue_count} overdue loans  ·  Outstanding fines: {fines:.2f}\n"
            "Loan period: 14 days  ·  Borrowing limit: 5 books per member  ·  Fine rate: 1.00 per day"
            .format(
                borrowed=data["borrowed"],
                returned_loans=data["returned_loans"],
                overdue_count=len(overdue),
                fines=total_fines,
            )
        )

    def refresh_all(self):
        if self.book_tree is not None:
            self.refresh_books()
        if self.member_tree is not None:
            self.refresh_members()
        if self.loan_tree is not None:
            self.refresh_loans()
        if self.reservation_tree is not None:
            self.refresh_reservations()
        if self.metric_vars:
            self.refresh_analytics()


class LoginScreen:
    def __init__(self, root, on_login):
        self.root = root
        self.on_login = on_login
        root.title("Librarian sign in")
        root.geometry("480x560")
        root.minsize(420, 500)

        page = ttk.Frame(root, style="App.TFrame")
        page.pack(fill="both", expand=True, padx=34, pady=26)
        ttk.Label(page, text="L", style="Header.Mark.TLabel").pack(pady=(15, 12))
        ttk.Label(page, text="Welcome back", style="PageTitle.TLabel").pack()
        ttk.Label(
            page,
            text="Sign in with your librarian account to continue.",
            style="PageHint.TLabel",
        ).pack(pady=(4, 17))

        card = ttk.LabelFrame(page, text="Account credentials")
        card.pack(fill="x", padx=12)
        ttk.Label(card, text="Username", style="Field.TLabel").pack(
            anchor="w", padx=9, pady=(8, 4)
        )
        self.username = ttk.Entry(card)
        self.username.pack(fill="x", padx=9)
        ttk.Label(card, text="Password", style="Field.TLabel").pack(
            anchor="w", padx=9, pady=(12, 4)
        )
        self.password = ttk.Entry(card, show="•")
        self.password.pack(fill="x", padx=9, pady=(0, 9))
        self.password.bind("<Return>", self._on_enter)
        ttk.Button(
            card,
            text="Sign in",
            style="Primary.TButton",
            command=self._sign_in,
        ).pack(fill="x", padx=9, pady=(5, 11))

        if authentication.default_password_active():
            ttk.Label(
                page,
                text="First-time administrator login:  default  /  default\n"
                     "Change the starter password after signing in.",
                style="PageHint.TLabel",
                justify="center",
            ).pack(pady=(18, 0))
        self.username.focus_set()

    def _on_enter(self, event):
        if event.widget in (self.username, self.password):
            self._sign_in()
        return "break"

    def _sign_in(self):
        try:
            account = authentication.authenticate(
                self.username.get(), self.password.get()
            )
        except sqlite3.Error as error:
            messagebox.showerror("Sign in", str(error), parent=self.root)
            return
        if account is None:
            messagebox.showerror(
                "Sign in",
                "The username or password is incorrect.",
                parent=self.root,
            )
            return
        self.on_login(account)


def main():
    root = tk.Tk()
    LibraryApp._configure_styles(root)
    database.initialize()
    database.seed_demo_data()
    authentication.ensure_default_admin()

    def clear_window():
        for child in root.winfo_children():
            child.destroy()

    def show_login():
        clear_window()
        LoginScreen(root, show_library)

    def show_library(account):
        clear_window()
        LibraryApp(root, account, show_login)

    show_login()
    root.mainloop()


if __name__ == "__main__":
    main()
