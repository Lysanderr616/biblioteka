
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import hashlib

db = sqlite3.connect("library.db")
cur = db.cursor()

cur.execute("""CREATE TABLE IF NOT EXISTS books(
id INTEGER PRIMARY KEY AUTOINCREMENT,
title TEXT, author TEXT, year TEXT, quantity INTEGER)""")

cur.execute("""CREATE TABLE IF NOT EXISTS loans(
id INTEGER PRIMARY KEY AUTOINCREMENT,
book_id INTEGER, reader TEXT, returned INTEGER DEFAULT 0)""")

cur.execute("""CREATE TABLE IF NOT EXISTS users(
username TEXT PRIMARY KEY, password TEXT, role TEXT)""")

def hash_password(p):
    return hashlib.sha256(p.encode()).hexdigest()

cur.execute("INSERT OR IGNORE INTO users VALUES(?,?,?)",
            ("admin", hash_password("admin123"), "admin"))
cur.execute("INSERT OR IGNORE INTO users VALUES(?,?,?)",
            ("librarian", hash_password("lib123"), "librarian"))
db.commit()

root = tk.Tk()
root.title("Управление библиотекой")
root.geometry("950x650")
root.withdraw()

role = ""

def login():
    global role
    cur.execute("SELECT role FROM users WHERE username=? AND password=?",
                (login_entry.get(), hash_password(pass_entry.get())))
    result = cur.fetchone()

    if result:
        role = result[0]
        login_window.destroy()
        root.deiconify()
        main_window()
    else:
        messagebox.showerror("Ошибка", "Неверный логин или пароль")

def main_window():
    for w in root.winfo_children():
        w.destroy()

    tk.Label(root, text="УПРАВЛЕНИЕ БИБЛИОТЕКОЙ",
             font=("Arial", 22, "bold")).pack(pady=10)
    tk.Label(root, text=f"Вы вошли как: {role}").pack()

    tabs = ttk.Notebook(root)
    tabs.pack(fill="both", expand=True, padx=10, pady=10)

    book_tab = ttk.Frame(tabs)
    loan_tab = ttk.Frame(tabs)

    tabs.add(book_tab, text="Каталог книг")
    tabs.add(loan_tab, text="Выдача и возврат")

    columns = ("ID", "Название", "Автор", "Год", "Количество")
    tree = ttk.Treeview(book_tab, columns=columns, show="headings")

    for c in columns:
        tree.heading(c, text=c)
        tree.column(c, width=150)

    tree.pack(fill="both", expand=True, padx=10, pady=10)

    title = tk.Entry(book_tab, width=30)
    author = tk.Entry(book_tab, width=30)
    year = tk.Entry(book_tab, width=30)
    quantity = tk.Entry(book_tab, width=30)

    def field(name, entry):
        tk.Label(book_tab, text=name).pack()
        entry.pack(pady=2)

    if role == "admin":
        field("Название книги", title)
        field("Автор", author)
        field("Год издания", year)
        field("Количество", quantity)

    def refresh():
        tree.delete(*tree.get_children())
        cur.execute("SELECT * FROM books")
        for row in cur.fetchall():
            tree.insert("", "end", values=row)

    def clear():
        for e in (title, author, year, quantity):
            e.delete(0, tk.END)

    def add():
        try:
            t, a, y = title.get().strip(), author.get().strip(), year.get().strip()
            q = int(quantity.get())

            if not t or not a or not y or q < 0:
                raise ValueError

            cur.execute("INSERT INTO books(title,author,year,quantity) VALUES(?,?,?,?)",
                        (t, a, y, q))
            db.commit()
            refresh()
            clear()
            messagebox.showinfo("Успех", "Книга добавлена")
        except ValueError:
            messagebox.showerror("Ошибка", "Проверьте данные")

    def select(event):
        if role != "admin" or not tree.selection():
            return
        values = tree.item(tree.selection()[0])["values"]
        clear()
        for e, v in zip((title, author, year, quantity), values[1:]):
            e.insert(0, v)

    def edit():
        if not tree.selection():
            return messagebox.showwarning("Ошибка", "Выберите книгу")
        try:
            values = tree.item(tree.selection()[0])["values"]
            t, a, y = title.get().strip(), author.get().strip(), year.get().strip()
            q = int(quantity.get())
            if not t or not a or not y or q < 0:
                raise ValueError

            cur.execute("""UPDATE books SET title=?,author=?,year=?,quantity=?
                           WHERE id=?""", (t, a, y, q, values[0]))
            db.commit()
            refresh()
            clear()
            messagebox.showinfo("Успех", "Книга изменена")
        except ValueError:
            messagebox.showerror("Ошибка", "Проверьте данные")

    def delete():
        if not tree.selection():
            return messagebox.showwarning("Ошибка", "Выберите книгу")
        book_id = tree.item(tree.selection()[0])["values"][0]

        cur.execute("SELECT COUNT(*) FROM loans WHERE book_id=? AND returned=0",
                    (book_id,))
        if cur.fetchone()[0]:
            return messagebox.showwarning("Ошибка", "Книга выдана читателю")

        if messagebox.askyesno("Удаление", "Удалить книгу?"):
            cur.execute("DELETE FROM books WHERE id=?", (book_id,))
            db.commit()
            refresh()
            clear()

    def search():
        tree.delete(*tree.get_children())
        query = search_entry.get()
        cur.execute("SELECT * FROM books WHERE title LIKE ? OR author LIKE ?",
                    (f"%{query}%", f"%{query}%"))
        for row in cur.fetchall():
            tree.insert("", "end", values=row)

    tree.bind("<<TreeviewSelect>>", select)

    if role == "admin":
        tk.Button(book_tab, text="Добавить книгу", command=add).pack(pady=3)
        tk.Button(book_tab, text="Изменить книгу", command=edit).pack(pady=3)
        tk.Button(book_tab, text="Удалить книгу", command=delete).pack(pady=3)

    search_entry = tk.Entry(book_tab, width=30)
    search_entry.pack(pady=5)
    tk.Button(book_tab, text="Поиск", command=search).pack()
    tk.Button(book_tab, text="Показать все", command=refresh).pack(pady=5)

    # ВЫДАЧА И ВОЗВРАТ

    loan_tree = ttk.Treeview(loan_tab,
        columns=("ID", "Книга", "Читатель", "Статус"), show="headings")

    for c in ("ID", "Книга", "Читатель", "Статус"):
        loan_tree.heading(c, text=c)
        loan_tree.column(c, width=200)

    loan_tree.pack(fill="both", expand=True, padx=10, pady=10)

    reader = tk.Entry(loan_tab, width=30)
    tk.Label(loan_tab, text="ФИО читателя").pack()
    reader.pack(pady=5)

    def refresh_loans():
        loan_tree.delete(*loan_tree.get_children())
        cur.execute("""SELECT loans.id, books.title, loans.reader, loans.returned
                       FROM loans JOIN books ON books.id=loans.book_id""")
        for row in cur.fetchall():
            status = "Возвращена" if row[3] else "На руках"
            loan_tree.insert("", "end", values=(row[0], row[1], row[2], status))

    def issue():
        if not tree.selection():
            return messagebox.showwarning("Ошибка", "Выберите книгу в каталоге")
        if not reader.get().strip():
            return messagebox.showwarning("Ошибка", "Введите имя читателя")

        book_id = tree.item(tree.selection()[0])["values"][0]
        cur.execute("SELECT quantity FROM books WHERE id=?", (book_id,))
        q = cur.fetchone()[0]

        if q <= 0:
            return messagebox.showerror("Ошибка", "Книги нет в наличии")

        cur.execute("INSERT INTO loans(book_id,reader) VALUES(?,?)",
                    (book_id, reader.get().strip()))
        cur.execute("UPDATE books SET quantity=quantity-1 WHERE id=?", (book_id,))
        db.commit()
        refresh()
        refresh_loans()
        reader.delete(0, tk.END)
        messagebox.showinfo("Успех", "Книга выдана")

    def return_book():
        if not loan_tree.selection():
            return messagebox.showwarning("Ошибка", "Выберите выдачу")

        loan_id = loan_tree.item(loan_tree.selection()[0])["values"][0]
        cur.execute("SELECT book_id,returned FROM loans WHERE id=?", (loan_id,))
        result = cur.fetchone()

        if result[1]:
            return messagebox.showinfo("Информация", "Книга уже возвращена")

        cur.execute("UPDATE loans SET returned=1 WHERE id=?", (loan_id,))
        cur.execute("UPDATE books SET quantity=quantity+1 WHERE id=?", (result[0],))
        db.commit()
        refresh()
        refresh_loans()
        messagebox.showinfo("Успех", "Книга возвращена")

    tk.Button(loan_tab, text="Выдать книгу", command=issue).pack(pady=5)
    tk.Button(loan_tab, text="Вернуть книгу", command=return_book).pack(pady=5)

    refresh()
    refresh_loans()

# ОКНО ВХОДА

login_window = tk.Toplevel(root)
login_window.title("Авторизация")
login_window.geometry("350x270")
login_window.resizable(False, False)

tk.Label(login_window, text="ВХОД В СИСТЕМУ",
         font=("Arial", 17, "bold")).pack(pady=20)

tk.Label(login_window, text="Логин").pack()
login_entry = tk.Entry(login_window)
login_entry.pack(pady=5)

tk.Label(login_window, text="Пароль").pack()
pass_entry = tk.Entry(login_window, show="*")
pass_entry.pack(pady=5)

tk.Button(login_window, text="Войти", command=login,
          width=20).pack(pady=15)

login_window.bind("<Return>", lambda event: login())
login_window.protocol("WM_DELETE_WINDOW", root.destroy)

root.mainloop()
db.close()
