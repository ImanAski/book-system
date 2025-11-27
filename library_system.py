# IMPORTS
from tkinter import ttk, messagebox
import tkinter as tk
from flask import Flask, render_template, request, redirect, url_for, flash, g
import sqlite3
import threading

# DATA LAYER


class Book:
    """Represents a single book entity."""

    def __init__(self, book_id, title, author, isbn, publication_year, available=True):
        self.book_id = book_id
        self.title = title
        self.author = author
        self.isbn = isbn
        self.publication_year = publication_year
        self.available = available

    @classmethod
    def from_db_row(cls, row):
        """Helper method to create a Book object from a database row."""
        if row is None:
            return None
        # SQLite stores booleans as integers (0 or 1)
        available = bool(row[5])
        return cls(row[0], row[1], row[2], row[3], row[4], available)


# GUI specific repo
class SQLiteBookRepository_GUI:
    """Repository for the single-threaded Tkinter GUI."""

    def __init__(self, db_name="library.db"):
        # for shamim, please read the readme for explanation
        # check_same_thread=False is safe for the single-threaded Tkinter mainloop.
        self.conn = sqlite3.connect(db_name, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self._create_table()

    def _create_table(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                isbn TEXT NOT NULL UNIQUE,
                publication_year INTEGER,
                available INTEGER NOT NULL DEFAULT 1
            )
        ''')
        self.conn.commit()

    def add_book(self, book):
        self.cursor.execute('''
            INSERT INTO books (title, author, isbn, publication_year, available)
            VALUES (?, ?, ?, ?, ?)
        ''', (book.title, book.author, book.isbn, book.publication_year, int(book.available)))
        self.conn.commit()
        return self.cursor.lastrowid

    def get_all_books(self):
        self.cursor.execute("SELECT * FROM books ORDER BY title")
        rows = self.cursor.fetchall()
        return [Book.from_db_row(row) for row in rows]

    def get_book_by_id(self, book_id):
        self.cursor.execute("SELECT * FROM books WHERE id = ?", (book_id,))
        row = self.cursor.fetchone()
        return Book.from_db_row(row)

    def update_book(self, book_id, updated_book):
        self.cursor.execute('''
            UPDATE books SET title = ?, author = ?, isbn = ?, publication_year = ?, available = ?
            WHERE id = ?
        ''', (updated_book.title, updated_book.author, updated_book.isbn,
              updated_book.publication_year, int(updated_book.available), book_id))
        self.conn.commit()
        return self.cursor.rowcount > 0

    def delete_book(self, book_id):
        self.cursor.execute("DELETE FROM books WHERE id = ?", (book_id,))
        self.conn.commit()
        return self.cursor.rowcount > 0

    def search_books(self, keyword):
        search_term = f"%{keyword}%"
        self.cursor.execute('''
            SELECT * FROM books 
            WHERE title LIKE ? OR author LIKE ? OR isbn LIKE ?
            ORDER BY title
        ''', (search_term, search_term, search_term))
        rows = self.cursor.fetchall()
        return [Book.from_db_row(row) for row in rows]

    def toggle_availability(self, book_id):
        self.cursor.execute('''
            UPDATE books SET available = NOT available WHERE id = ?
        ''', (book_id,))
        self.conn.commit()
        return self.cursor.rowcount > 0


# Web Specific Repo
class SQLiteBookRepository_Web:
    """Repository for the multi-threaded Flask Web App."""

    def __init__(self, db_name="library.db"):
        self.db_name = db_name
        # for shamim, please read the readme for explanation
        # No connection is created here. It's managed per-request.

    def _get_cursor(self):
        """Gets a cursor for the current request's connection."""
        from flask import g
        if 'db_conn' not in g:
            g.db_conn = sqlite3.connect(self.db_name)
            self._create_table_if_not_exists(g.db_conn)
        return g.db_conn.cursor()

    def _create_table_if_not_exists(self, conn):
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                isbn TEXT NOT NULL UNIQUE,
                publication_year INTEGER,
                available INTEGER NOT NULL DEFAULT 1
            )
        ''')
        conn.commit()

    def add_book(self, book):
        cursor = self._get_cursor()
        cursor.execute('''
            INSERT INTO books (title, author, isbn, publication_year, available) 
            VALUES (?, ?, ?, ?, ?)
        ''', (book.title, book.author, book.isbn, book.publication_year, int(book.available)))
        from flask import g
        g.db_conn.commit()
        return cursor.lastrowid

    def get_all_books(self):
        cursor = self._get_cursor()
        cursor.execute("SELECT * FROM books ORDER BY title")
        rows = cursor.fetchall()
        return [Book.from_db_row(row) for row in rows]

    def get_book_by_id(self, book_id):
        cursor = self._get_cursor()
        cursor.execute("SELECT * FROM books WHERE id = ?", (book_id,))
        row = cursor.fetchone()
        return Book.from_db_row(row)

    def update_book(self, book_id, updated_book):
        cursor = self._get_cursor()
        cursor.execute('''
            UPDATE books SET title = ?, author = ?, isbn = ?, publication_year = ?, available = ?
            WHERE id = ?
        ''', (updated_book.title, updated_book.author, updated_book.isbn,
              updated_book.publication_year, int(updated_book.available), book_id))
        from flask import g
        g.db_conn.commit()
        return cursor.rowcount > 0

    def delete_book(self, book_id):
        cursor = self._get_cursor()
        cursor.execute("DELETE FROM books WHERE id = ?", (book_id,))
        from flask import g
        g.db_conn.commit()
        return cursor.rowcount > 0

    def search_books(self, keyword):
        cursor = self._get_cursor()
        search_term = f"%{keyword}%"
        cursor.execute('''
            SELECT * FROM books 
            WHERE title LIKE ? OR author LIKE ? OR isbn LIKE ?
            ORDER BY title
        ''', (search_term, search_term, search_term))
        rows = cursor.fetchall()
        return [Book.from_db_row(row) for row in rows]

    def toggle_availability(self, book_id):
        cursor = self._get_cursor()
        cursor.execute('''
            UPDATE books SET available = NOT available WHERE id = ?
        ''', (book_id,))
        from flask import g
        g.db_conn.commit()
        return cursor.rowcount > 0

# BUSINESS LOGIC LAYER


class BookService:
    def __init__(self, repository):
        self.repository = repository

    def add_book(self, title, author, isbn, publication_year):
        if not title or not author or not isbn:
            raise ValueError("Title, author, and ISBN are required")
        try:
            publication_year = int(publication_year)
        except ValueError:
            raise ValueError("Publication year must be a number")
        book = Book(None, title, author, isbn, publication_year)
        return self.repository.add_book(book)

    def get_all_books(self): return self.repository.get_all_books()

    def get_book_by_id(
        self, book_id): return self.repository.get_book_by_id(book_id)

    def update_book(self, book_id, title, author, isbn, publication_year):
        if not title or not author or not isbn:
            raise ValueError("Title, author, and ISBN are required")
        try:
            publication_year = int(publication_year)
        except ValueError:
            raise ValueError("Publication year must be a number")
        book = self.repository.get_book_by_id(book_id)
        if not book:
            raise ValueError("Book not found")
        updated_book = Book(book_id, title, author, isbn,
                            publication_year, book.available)
        return self.repository.update_book(book_id, updated_book)

    def delete_book(self, book_id):
        book = self.repository.get_book_by_id(book_id)
        if not book:
            raise ValueError("Book not found")
        return self.repository.delete_book(book_id)

    def search_books(self, keyword):
        if not keyword:
            raise ValueError("Search keyword is required")
        return self.repository.search_books(keyword)

    def toggle_availability(self, book_id):
        book = self.repository.get_book_by_id(book_id)
        if not book:
            raise ValueError("Book not found")
        return self.repository.toggle_availability(book_id)


# PRESENTATION LAYER

# Web
web_app = Flask(__name__)
web_app.secret_key = 'super_secret_key'

web_repository = SQLiteBookRepository_Web()
web_service = BookService(web_repository)


@web_app.teardown_appcontext
def close_connection(exception):
    """Closes the database connection at the end of the request."""
    db = g.pop('db_conn', None)
    if db is not None:
        db.close()


@web_app.route('/')
def list_books():
    books = web_service.get_all_books()
    return render_template('list_books.html', books=books)


@web_app.route('/add', methods=['GET', 'POST'])
def add_book():
    if request.method == 'POST':
        try:
            title, author, isbn, year = request.form['title'], request.form[
                'author'], request.form['isbn'], request.form['publication_year']
            web_service.add_book(title, author, isbn, year)
            flash('Book added successfully!', 'success')
            return redirect(url_for('list_books'))
        except ValueError as e:
            flash(f'Error: {e}', 'danger')
    return render_template('add_book.html')


@web_app.route('/edit/<int:book_id>', methods=['GET', 'POST'])
def edit_book(book_id):
    book = web_service.get_book_by_id(book_id)
    if not book:
        flash('Book not found.', 'danger')
        return redirect(url_for('list_books'))
    if request.method == 'POST':
        try:
            title, author, isbn, year = request.form['title'], request.form[
                'author'], request.form['isbn'], request.form['publication_year']
            web_service.update_book(book_id, title, author, isbn, year)
            flash('Book updated successfully!', 'success')
            return redirect(url_for('list_books'))
        except ValueError as e:
            flash(f'Error: {e}', 'danger')
    return render_template('edit_book.html', book=book)


@web_app.route('/delete/<int:book_id>', methods=['POST'])
def delete_book(book_id):
    try:
        web_service.delete_book(book_id)
        flash('Book deleted successfully!', 'success')
    except ValueError as e:
        flash(f'Error: {e}', 'danger')
    return redirect(url_for('list_books'))


@web_app.route('/toggle/<int:book_id>', methods=['POST'])
def toggle_availability(book_id):
    try:
        web_service.toggle_availability(book_id)
        flash('Book availability updated!', 'info')
    except ValueError as e:
        flash(f'Error: {e}', 'danger')
    return redirect(url_for('list_books'))


@web_app.route('/search', methods=['GET', 'POST'])
def search_books():
    results, keyword = [], ""
    if request.method == 'POST':
        keyword = request.form['keyword']
        try:
            results = web_service.search_books(keyword)
        except ValueError as e:
            flash(f'Error: {e}', 'danger')
    return render_template('search_books.html', results=results, keyword=keyword)


# GUI
class LibraryApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Library Management System (Desktop)")
        self.root.geometry("800x600")

        self.repository = SQLiteBookRepository_GUI()
        self.service = BookService(self.repository)

        self.tab_control = ttk.Notebook(root)
        self.tab1 = ttk.Frame(self.tab_control)
        self.tab_control.add(self.tab1, text='Manage Books')
        self.tab2 = ttk.Frame(self.tab_control)
        self.tab_control.add(self.tab2, text='Search Books')
        self.tab_control.pack(expand=1, fill="both")

        self.setup_manage_books_form()
        self.setup_search_books_form()
        self.refresh_books_list()

    def setup_manage_books_form(self):
        input_frame = ttk.LabelFrame(self.tab1, text="Book Details")
        input_frame.pack(padx=10, pady=10, fill="x")
        ttk.Label(input_frame, text="Title:").grid(
            row=0, column=0, padx=5, pady=5, sticky="w")
        self.title_entry = ttk.Entry(input_frame, width=40)
        self.title_entry.grid(row=0, column=1, padx=5, pady=5)
        ttk.Label(input_frame, text="Author:").grid(
            row=1, column=0, padx=5, pady=5, sticky="w")
        self.author_entry = ttk.Entry(input_frame, width=40)
        self.author_entry.grid(row=1, column=1, padx=5, pady=5)
        ttk.Label(input_frame, text="ISBN:").grid(
            row=2, column=0, padx=5, pady=5, sticky="w")
        self.isbn_entry = ttk.Entry(input_frame, width=40)
        self.isbn_entry.grid(row=2, column=1, padx=5, pady=5)
        ttk.Label(input_frame, text="Publication Year:").grid(
            row=3, column=0, padx=5, pady=5, sticky="w")
        self.year_entry = ttk.Entry(input_frame, width=40)
        self.year_entry.grid(row=3, column=1, padx=5, pady=5)
        button_frame = ttk.Frame(self.tab1)
        button_frame.pack(padx=10, pady=5, fill="x")
        ttk.Button(button_frame, text="Add Book",
                   command=self.add_book).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Update Book",
                   command=self.update_book).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Delete Book",
                   command=self.delete_book).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Clear Form",
                   command=self.clear_form).pack(side="left", padx=5)
        ttk.Button(button_frame, text="Toggle Availability",
                   command=self.toggle_availability).pack(side="left", padx=5)
        list_frame = ttk.LabelFrame(self.tab1, text="Books List")
        list_frame.pack(padx=10, pady=10, fill="both", expand=True)
        columns = ("ID", "Title", "Author", "ISBN", "Year", "Available")
        self.books_tree = ttk.Treeview(
            list_frame, columns=columns, show="headings")
        for col in columns:
            self.books_tree.heading(col, text=col)
            self.books_tree.column(col, width=100)
        self.books_tree.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(
            list_frame, orient="vertical", command=self.books_tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.books_tree.configure(yscrollcommand=scrollbar.set)
        self.books_tree.bind("<<TreeviewSelect>>", self.on_book_select)

    def setup_search_books_form(self):
        search_frame = ttk.LabelFrame(self.tab2, text="Search Books")
        search_frame.pack(padx=10, pady=10, fill="x")
        ttk.Label(search_frame, text="Search Keyword:").pack(
            side="left", padx=5, pady=5)
        self.search_entry = ttk.Entry(search_frame, width=40)
        self.search_entry.pack(side="left", padx=5, pady=5)
        ttk.Button(search_frame, text="Search", command=self.search_books).pack(
            side="left", padx=5, pady=5)
        results_frame = ttk.LabelFrame(self.tab2, text="Search Results")
        results_frame.pack(padx=10, pady=10, fill="both", expand=True)
        columns = ("ID", "Title", "Author", "ISBN", "Year", "Available")
        self.search_tree = ttk.Treeview(
            results_frame, columns=columns, show="headings")
        for col in columns:
            self.search_tree.heading(col, text=col)
            self.search_tree.column(col, width=100)
        self.search_tree.pack(fill="both", expand=True)
        search_scrollbar = ttk.Scrollbar(
            results_frame, orient="vertical", command=self.search_tree.yview)
        search_scrollbar.pack(side="right", fill="y")
        self.search_tree.configure(yscrollcommand=search_scrollbar.set)

    def refresh_books_list(self):
        for item in self.books_tree.get_children():
            self.books_tree.delete(item)
        for book in self.service.get_all_books():
            self.books_tree.insert("", "end", values=(book.book_id, book.title, book.author,
                                   book.isbn, book.publication_year, "Yes" if book.available else "No"))

    def on_book_select(self, event):
        selection = self.books_tree.selection()
        if not selection:
            return
        book_id = self.books_tree.item(selection[0])["values"][0]
        book = self.service.get_book_by_id(book_id)
        if book:
            self.title_entry.delete(0, tk.END)
            self.title_entry.insert(0, book.title)
            self.author_entry.delete(0, tk.END)
            self.author_entry.insert(0, book.author)
            self.isbn_entry.delete(0, tk.END)
            self.isbn_entry.insert(0, book.isbn)
            self.year_entry.delete(0, tk.END)
            self.year_entry.insert(0, book.publication_year)

    def add_book(self):
        try:
            title, author, isbn, year = self.title_entry.get(
            ), self.author_entry.get(), self.isbn_entry.get(), self.year_entry.get()
        except Exception as e:
            messagebox.showerror("Error", str(e))
            return
        try:
            self.service.add_book(title, author, isbn, year)
            self.clear_form()
            self.refresh_books_list()
            messagebox.showinfo("Success", "Book added successfully!")
        except ValueError as e:
            messagebox.showerror("Error", str(e))

    def update_book(self):
        selection = self.books_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a book to update")
            return
        try:
            book_id = self.books_tree.item(selection[0])["values"][0]
            title, author, isbn, year = self.title_entry.get(
            ), self.author_entry.get(), self.isbn_entry.get(), self.year_entry.get()
            self.service.update_book(book_id, title, author, isbn, year)
            self.clear_form()
            self.refresh_books_list()
            messagebox.showinfo("Success", "Book updated successfully!")
        except ValueError as e:
            messagebox.showerror("Error", str(e))

    def delete_book(self):
        selection = self.books_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a book to delete")
            return
        if messagebox.askyesno("Confirm", "Are you sure you want to delete this book?"):
            try:
                book_id = self.books_tree.item(selection[0])["values"][0]
                self.service.delete_book(book_id)
                self.clear_form()
                self.refresh_books_list()
                messagebox.showinfo("Success", "Book deleted successfully!")
            except ValueError as e:
                messagebox.showerror("Error", str(e))

    def toggle_availability(self):
        selection = self.books_tree.selection()
        if not selection:
            messagebox.showwarning(
                "Warning", "Please select a book to toggle availability")
            return
        try:
            book_id = self.books_tree.item(selection[0])["values"][0]
            self.service.toggle_availability(book_id)
            self.refresh_books_list()
            messagebox.showinfo(
                "Success", "Book availability updated successfully!")
        except ValueError as e:
            messagebox.showerror("Error", str(e))

    def search_books(self):
        keyword = self.search_entry.get()
        if not keyword:
            messagebox.showwarning("Warning", "Please enter a search keyword")
            return
        try:
            for item in self.search_tree.get_children():
                self.search_tree.delete(item)
            for book in self.service.search_books(keyword):
                self.search_tree.insert("", "end", values=(
                    book.book_id, book.title, book.author, book.isbn, book.publication_year, "Yes" if book.available else "No"))
        except ValueError as e:
            messagebox.showerror("Error", str(e))

    def clear_form(self):
        self.title_entry.delete(0, tk.END)
        self.author_entry.delete(0, tk.END)
        self.isbn_entry.delete(0, tk.END)
        self.year_entry.delete(0, tk.END)


# Main
if __name__ == "__main__":
    # Choose Interface here

    # Uncomment To run the WEB INTERFACE
    web_app.run(debug=True)

    # Uncomment To run the DESKTOP GUI
    # root = tk.Tk()
    # app = LibraryApp(root)
    # root.mainloop()
