
from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from datetime import datetime
from functools import wraps
import os
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "loop-latte-pas-secret"
DB_NAME = "looplatte.db"
UPLOAD_FOLDER = os.path.join("static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

def get_db():
    con = sqlite3.connect(DB_NAME)
    con.row_factory = sqlite3.Row
    return con

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def make_password(password):
    return generate_password_hash(password)

def password_matches(stored_password, input_password):
    # Backward compatible: database lama yang masih plain text tetap bisa login.
    try:
        if check_password_hash(stored_password, input_password):
            return True
    except ValueError:
        pass
    return stored_password == input_password

class UserModel:
    @staticmethod
    def search(keyword=""):
        con = get_db()
        if keyword:
            like = f"%{keyword}%"
            data = con.execute(
                """SELECT * FROM users
                   WHERE username LIKE ? OR nama LIKE ? OR role LIKE ?
                   ORDER BY id DESC""",
                (like, like, like)
            ).fetchall()
        else:
            data = con.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
        con.close()
        return data

    @staticmethod
    def find_by_login(username, password):
        con = get_db()
        user = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        con.close()
        if user and password_matches(user["password"], password):
            return user
        return None

class MenuModel:
    @staticmethod
    def search(keyword="", kategori="all"):
        con = get_db()
        conditions = []
        params = []

        if keyword:
            like = f"%{keyword}%"
            conditions.append("(nama LIKE ? OR deskripsi LIKE ? OR kategori LIKE ?)")
            params.extend([like, like, like])

        if kategori and kategori != "all":
            conditions.append("kategori=?")
            params.append(kategori)

        sql = "SELECT * FROM menu"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY kategori, nama"

        data = con.execute(sql, params).fetchall()
        con.close()
        return data

class TransactionModel:
    @staticmethod
    def search(keyword=""):
        con = get_db()
        if keyword:
            like = f"%{keyword}%"
            transaksi = con.execute(
                """SELECT * FROM transaksi
                   WHERE kode LIKE ? OR nama_pemesan LIKE ? OR nomor_meja LIKE ?
                   OR tipe_pesanan LIKE ? OR metode_pembayaran LIKE ?
                   OR status_pembayaran LIKE ? OR tanggal LIKE ?
                   ORDER BY id DESC""",
                (like, like, like, like, like, like, like)
            ).fetchall()
            total = con.execute(
                """SELECT COALESCE(SUM(total),0) FROM transaksi
                   WHERE kode LIKE ? OR nama_pemesan LIKE ? OR nomor_meja LIKE ?
                   OR tipe_pesanan LIKE ? OR metode_pembayaran LIKE ?
                   OR status_pembayaran LIKE ? OR tanggal LIKE ?""",
                (like, like, like, like, like, like, like)
            ).fetchone()[0]
        else:
            transaksi = con.execute("SELECT * FROM transaksi ORDER BY id DESC").fetchall()
            total = con.execute("SELECT COALESCE(SUM(total),0) FROM transaksi").fetchone()[0]
        con.close()
        return transaksi, total

def init_db():
    con = get_db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            nama TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('super_admin','admin','user'))
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS menu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT NOT NULL,
            kategori TEXT NOT NULL,
            harga INTEGER NOT NULL,
            deskripsi TEXT NOT NULL,
            gambar TEXT NOT NULL,
            best_seller INTEGER DEFAULT 0,
            rating REAL DEFAULT 4.8,
            estimasi TEXT DEFAULT '5 min'
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS transaksi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kode TEXT NOT NULL,
            nama_pemesan TEXT NOT NULL,
            nomor_meja TEXT NOT NULL,
            tipe_pesanan TEXT NOT NULL,
            metode_pembayaran TEXT NOT NULL,
            status_pembayaran TEXT NOT NULL,
            subtotal INTEGER NOT NULL,
            diskon INTEGER NOT NULL,
            pajak INTEGER NOT NULL,
            total INTEGER NOT NULL,
            catatan TEXT,
            tanggal TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS transaksi_detail (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaksi_id INTEGER NOT NULL,
            menu_id INTEGER NOT NULL,
            nama_menu TEXT NOT NULL,
            harga INTEGER NOT NULL,
            qty INTEGER NOT NULL,
            FOREIGN KEY(transaksi_id) REFERENCES transaksi(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS transaksi_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaksi_id INTEGER,
            kode TEXT,
            aktivitas TEXT,
            waktu TEXT
        )
    """)

    cur.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_transaksi_insert
        AFTER INSERT ON transaksi
        BEGIN
            INSERT INTO transaksi_log(transaksi_id,kode,aktivitas,waktu)
            VALUES(NEW.id, NEW.kode, 'Transaksi baru dibuat', datetime('now','localtime'));
        END;
    """)

    users_count = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if users_count == 0:
        cur.executemany(
            "INSERT INTO users(username,password,nama,role) VALUES(?,?,?,?)",
            [
                ("superadmin", make_password("12345"), "Super Admin", "super_admin"),
                ("admin", make_password("12345"), "Admin Cafe", "admin"),
                ("user", make_password("12345"), "User Biasa", "user"),
            ]
        )

    menu_count = cur.execute("SELECT COUNT(*) FROM menu").fetchone()[0]
    if menu_count == 0:
        menus = [
            ("Loop Signature Latte","coffee",29000,"Espresso, susu creamy, dan caramel note.","assets/produk-loop-latte.jpg",1,4.9,"6 min"),
            ("Midnight Espresso","coffee",19000,"Kopi pekat dengan karakter bold.","assets/produk-espresso.jpg",0,4.7,"4 min"),
            ("Velvet Cappuccino","coffee",27000,"Foam tebal, espresso hangat, rasa seimbang.","assets/produk-cappuccino.jpg",1,4.8,"7 min"),
            ("Classic Americano","coffee",22000,"Americano ringan untuk penikmat kopi simpel.","assets/produk-americano.jpg",0,4.6,"5 min"),
            ("Creamy Chocolate","noncoffee",25000,"Coklat creamy untuk non-coffee lover.","assets/produk-chocolate.jpg",0,4.7,"6 min"),
            ("Matcha Cloud","noncoffee",30000,"Matcha lembut dengan rasa earthy.","assets/produk-matcha.jpg",1,4.9,"7 min"),
            ("Truffle Fries","food",26000,"Kentang renyah dengan aroma truffle gurih.","assets/produk-fries.jpg",1,4.8,"10 min"),
            ("Chicken Toast","food",34000,"Toast isi ayam, sayur, dan saus spesial.","assets/produk-toast.jpg",0,4.6,"12 min"),
            ("Dark Brownies","dessert",24000,"Brownies coklat padat dan lembut.","assets/produk-brownies.jpg",1,4.9,"5 min"),
            ("Caramel Cheesecake","dessert",32000,"Cheesecake lembut dengan caramel sauce.","assets/produk-cheesecake.jpg",0,4.8,"5 min"),
        ]
        cur.executemany(
            "INSERT INTO menu(nama,kategori,harga,deskripsi,gambar,best_seller,rating,estimasi) VALUES(?,?,?,?,?,?,?,?)",
            menus
        )

    con.commit()
    con.close()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Silakan login dulu.", "error")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                flash("Silakan login dulu.", "error")
                return redirect(url_for("login"))
            if session.get("role") not in roles:
                flash("Akses ditolak untuk role kamu.", "error")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def rupiah(value):
    return "Rp{:,.0f}".format(value).replace(",", ".")

app.jinja_env.filters["rupiah"] = rupiah

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/init")
def init_route():
    init_db()
    return "Database berhasil dibuat. Silakan buka /login"

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","").strip()

        user = UserModel.find_by_login(username, password)

        if user:
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["nama"] = user["nama"]
            session["role"] = user["role"]
            flash("Login berhasil.", "success")
            return redirect(url_for("dashboard"))

        flash("Username atau password salah.", "error")

    return render_template("login.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","").strip()
        nama = request.form.get("nama","").strip()

        if not username or not password or not nama:
            flash("Semua field wajib diisi.", "error")
            return redirect(url_for("register"))

        con = get_db()
        try:
            con.execute(
                "INSERT INTO users(username,password,nama,role) VALUES(?,?,?,?)",
                (username, make_password(password), nama, "user")
            )
            con.commit()
            flash("Registrasi berhasil. Silakan login.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username sudah digunakan.", "error")
        finally:
            con.close()

    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Logout berhasil.", "success")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    con = get_db()
    total_menu = con.execute("SELECT COUNT(*) FROM menu").fetchone()[0]
    total_user = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_transaksi = con.execute("SELECT COUNT(*) FROM transaksi").fetchone()[0]
    total_penjualan = con.execute("SELECT COALESCE(SUM(total),0) FROM transaksi").fetchone()[0]
    menus = con.execute("SELECT * FROM menu ORDER BY id DESC LIMIT 5").fetchall()
    transaksi = con.execute("SELECT * FROM transaksi ORDER BY id DESC LIMIT 6").fetchall()
    con.close()
    return render_template("dashboard.html", total_menu=total_menu, total_user=total_user,
                           total_transaksi=total_transaksi, total_penjualan=total_penjualan,
                           menus=menus, transaksi=transaksi)

@app.route("/order")
@login_required
def order():
    q = request.args.get("q","").strip()
    kategori = request.args.get("kategori","all")
    menus = MenuModel.search(q, kategori)
    return render_template("order.html", menus=menus, q=q, kategori=kategori)

@app.route("/checkout", methods=["POST"])
@login_required
def checkout():
    menu_ids = request.form.getlist("menu_id")
    qtys = request.form.getlist("qty")

    items = []
    subtotal = 0
    con = get_db()

    for menu_id, qty in zip(menu_ids, qtys):
        try:
            qty = int(qty)
        except ValueError:
            qty = 0
        if qty <= 0:
            continue

        menu = con.execute("SELECT * FROM menu WHERE id=?", (menu_id,)).fetchone()
        if menu:
            line_total = menu["harga"] * qty
            subtotal += line_total
            items.append({"menu": menu, "qty": qty, "line_total": line_total})

    con.close()

    if not items:
        flash("Minimal pilih satu menu.", "error")
        return redirect(url_for("order"))

    diskon = int(subtotal * 0.10) if subtotal >= 50000 else 0
    pajak = int((subtotal - diskon) * 0.10)
    total = subtotal - diskon + pajak

    return render_template("checkout.html", items=items, subtotal=subtotal, diskon=diskon, pajak=pajak, total=total)

@app.route("/transaksi/simpan", methods=["POST"])
@login_required
def simpan_transaksi():
    nama_pemesan = request.form.get("nama_pemesan")
    nomor_meja = request.form.get("nomor_meja")
    tipe_pesanan = request.form.get("tipe_pesanan")
    metode_pembayaran = request.form.get("metode_pembayaran")
    status_pembayaran = request.form.get("status_pembayaran")
    catatan = request.form.get("catatan")
    subtotal = int(request.form.get("subtotal"))
    diskon = int(request.form.get("diskon"))
    pajak = int(request.form.get("pajak"))
    total = int(request.form.get("total"))
    kode = "LL-" + datetime.now().strftime("%H%M%S")
    tanggal = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    menu_ids = request.form.getlist("menu_id")
    qtys = request.form.getlist("qty")

    con = get_db()
    cur = con.cursor()
    cur.execute("""
        INSERT INTO transaksi(kode,nama_pemesan,nomor_meja,tipe_pesanan,metode_pembayaran,status_pembayaran,subtotal,diskon,pajak,total,catatan,tanggal)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
    """, (kode,nama_pemesan,nomor_meja,tipe_pesanan,metode_pembayaran,status_pembayaran,subtotal,diskon,pajak,total,catatan,tanggal))
    transaksi_id = cur.lastrowid

    for menu_id, qty in zip(menu_ids, qtys):
        qty = int(qty)
        if qty <= 0:
            continue
        menu = con.execute("SELECT * FROM menu WHERE id=?", (menu_id,)).fetchone()
        if menu:
            cur.execute("""
                INSERT INTO transaksi_detail(transaksi_id,menu_id,nama_menu,harga,qty)
                VALUES(?,?,?,?,?)
            """, (transaksi_id, menu["id"], menu["nama"], menu["harga"], qty))

    con.commit()
    con.close()
    flash("Transaksi berhasil disimpan.", "success")
    return redirect(url_for("struk", transaksi_id=transaksi_id))

@app.route("/struk/<int:transaksi_id>")
@login_required
def struk(transaksi_id):
    con = get_db()
    trx = con.execute("SELECT * FROM transaksi WHERE id=?", (transaksi_id,)).fetchone()
    detail = con.execute("SELECT * FROM transaksi_detail WHERE transaksi_id=?", (transaksi_id,)).fetchall()
    con.close()
    if not trx:
        flash("Transaksi tidak ditemukan.", "error")
        return redirect(url_for("dashboard"))
    return render_template("struk.html", trx=trx, detail=detail)

@app.route("/laporan")
@roles_required("super_admin","admin")
def laporan():
    q = request.args.get("q","").strip()
    transaksi, total = TransactionModel.search(q)
    return render_template("laporan.html", transaksi=transaksi, total=total, q=q)

@app.route("/menu")
@roles_required("super_admin","admin")
def menu_admin():
    q = request.args.get("q","").strip()
    kategori = request.args.get("kategori","all")
    menus = MenuModel.search(q, kategori)
    return render_template("menu_admin.html", menus=menus, q=q, kategori=kategori)

@app.route("/menu/tambah", methods=["GET","POST"])
@roles_required("super_admin","admin")
def menu_tambah():
    if request.method == "POST":
        nama = request.form["nama"]
        kategori = request.form["kategori"]
        harga = int(request.form["harga"])
        deskripsi = request.form["deskripsi"]
        best_seller = 1 if request.form.get("best_seller") else 0
        rating = float(request.form.get("rating") or 4.8)
        estimasi = request.form.get("estimasi") or "5 min"
        gambar = "assets/produk-placeholder.jpg"

        file = request.files.get("gambar")
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            gambar = "uploads/" + filename

        con = get_db()
        con.execute("""
            INSERT INTO menu(nama,kategori,harga,deskripsi,gambar,best_seller,rating,estimasi)
            VALUES(?,?,?,?,?,?,?,?)
        """, (nama,kategori,harga,deskripsi,gambar,best_seller,rating,estimasi))
        con.commit()
        con.close()
        flash("Menu berhasil ditambahkan.", "success")
        return redirect(url_for("menu_admin"))

    return render_template("menu_form.html", menu=None)

@app.route("/menu/edit/<int:id>", methods=["GET","POST"])
@roles_required("super_admin","admin")
def menu_edit(id):
    con = get_db()
    menu = con.execute("SELECT * FROM menu WHERE id=?", (id,)).fetchone()

    if not menu:
        con.close()
        flash("Menu tidak ditemukan.", "error")
        return redirect(url_for("menu_admin"))

    if request.method == "POST":
        nama = request.form["nama"]
        kategori = request.form["kategori"]
        harga = int(request.form["harga"])
        deskripsi = request.form["deskripsi"]
        best_seller = 1 if request.form.get("best_seller") else 0
        rating = float(request.form.get("rating") or 4.8)
        estimasi = request.form.get("estimasi") or "5 min"
        gambar = menu["gambar"]

        file = request.files.get("gambar")
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            gambar = "uploads/" + filename

        con.execute("""
            UPDATE menu SET nama=?, kategori=?, harga=?, deskripsi=?, gambar=?, best_seller=?, rating=?, estimasi=?
            WHERE id=?
        """, (nama,kategori,harga,deskripsi,gambar,best_seller,rating,estimasi,id))
        con.commit()
        con.close()
        flash("Menu berhasil diupdate.", "success")
        return redirect(url_for("menu_admin"))

    con.close()
    return render_template("menu_form.html", menu=menu)

@app.route("/menu/hapus/<int:id>", methods=["POST"])
@roles_required("super_admin","admin")
def menu_hapus(id):
    con = get_db()
    con.execute("DELETE FROM menu WHERE id=?", (id,))
    con.commit()
    con.close()
    flash("Menu berhasil dihapus.", "success")
    return redirect(url_for("menu_admin"))

@app.route("/users")
@roles_required("super_admin")
def users():
    q = request.args.get("q","").strip()
    users = UserModel.search(q)
    return render_template("users.html", users=users, q=q)

@app.route("/users/tambah", methods=["GET","POST"])
@roles_required("super_admin")
def user_tambah():
    if request.method == "POST":
        con = get_db()
        try:
            con.execute("INSERT INTO users(username,password,nama,role) VALUES(?,?,?,?)",
                        (request.form["username"], make_password(request.form["password"]), request.form["nama"], request.form["role"]))
            con.commit()
            flash("User berhasil ditambahkan.", "success")
        except sqlite3.IntegrityError:
            flash("Username sudah digunakan.", "error")
        finally:
            con.close()
        return redirect(url_for("users"))
    return render_template("user_form.html", user=None)

@app.route("/users/edit/<int:id>", methods=["GET","POST"])
@roles_required("super_admin")
def user_edit(id):
    con = get_db()
    user = con.execute("SELECT * FROM users WHERE id=?", (id,)).fetchone()
    if not user:
        con.close()
        flash("User tidak ditemukan.", "error")
        return redirect(url_for("users"))

    if request.method == "POST":
        new_password = request.form.get("password","").strip()
        final_password = make_password(new_password) if new_password else user["password"]
        try:
            con.execute("UPDATE users SET username=?, password=?, nama=?, role=? WHERE id=?",
                        (request.form["username"], final_password, request.form["nama"], request.form["role"], id))
            con.commit()
            flash("User berhasil diupdate.", "success")
        except sqlite3.IntegrityError:
            flash("Username sudah digunakan.", "error")
        finally:
            con.close()
        return redirect(url_for("users"))

    con.close()
    return render_template("user_form.html", user=user)

@app.route("/users/hapus/<int:id>", methods=["POST"])
@roles_required("super_admin")
def user_hapus(id):
    if id == session.get("user_id"):
        flash("Tidak bisa menghapus akun yang sedang dipakai.", "error")
        return redirect(url_for("users"))

    con = get_db()
    con.execute("DELETE FROM users WHERE id=?", (id,))
    con.commit()
    con.close()
    flash("User berhasil dihapus.", "success")
    return redirect(url_for("users"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
