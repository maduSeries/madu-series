import os, sqlite3
from functools import wraps
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "madu_series.db"
UPLOAD_DIR = BASE / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_IMAGES = {"png", "jpg", "jpeg", "webp", "gif"}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deploying")
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
          email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
          role TEXT NOT NULL DEFAULT 'member', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS series(
          id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
          description TEXT DEFAULT '', genre TEXT DEFAULT 'ทั่วไป',
          year INTEGER, poster TEXT DEFAULT '', featured INTEGER DEFAULT 0,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS episodes(
          id INTEGER PRIMARY KEY AUTOINCREMENT, series_id INTEGER NOT NULL,
          season INTEGER NOT NULL DEFAULT 1, episode_number INTEGER NOT NULL,
          title TEXT NOT NULL, video_url TEXT NOT NULL, duration TEXT DEFAULT '',
          FOREIGN KEY(series_id) REFERENCES series(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS watch_history(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          episode_id INTEGER NOT NULL, watched_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(user_id, episode_id),
          FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
          FOREIGN KEY(episode_id) REFERENCES episodes(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS favorites(
          user_id INTEGER NOT NULL, series_id INTEGER NOT NULL,
          PRIMARY KEY(user_id, series_id),
          FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
          FOREIGN KEY(series_id) REFERENCES series(id) ON DELETE CASCADE
        );
        """)
        admin_email = os.environ.get("ADMIN_EMAIL", "admin@madu.local")
        admin_password = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")
        admin = con.execute("SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
        if not admin:
            con.execute("INSERT INTO users(username,email,password_hash,role) VALUES(?,?,?,?)",
                        ("admin", admin_email, generate_password_hash(admin_password), "admin"))
        count = con.execute("SELECT COUNT(*) AS n FROM series").fetchone()["n"]
        if count == 0:
            con.execute("""INSERT INTO series(title,description,genre,year,poster,featured)
                VALUES(?,?,?,?,?,1)""",
                ("คืนที่ดาวพร่างพราว", "เรื่องราวความรัก มิตรภาพ และความลับที่ค่อย ๆ เปิดเผย เมื่อโชคชะตาพาคนแปลกหน้ามาพบกัน", "โรแมนติก", 2026, ""))
            sid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
            con.execute("INSERT INTO episodes(series_id,season,episode_number,title,video_url) VALUES(?,?,?,?,?)",
                        (sid, 1, 1, "จุดเริ่มต้น", "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"))

def current_user():
    if "user_id" not in session:
        return None
    with db() as con:
        return con.execute("SELECT id,username,email,role FROM users WHERE id=?", (session["user_id"],)).fetchone()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("กรุณาเข้าสู่ระบบก่อนใช้งาน", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            flash("กรุณาเข้าสู่ระบบก่อน", "warning")
            return redirect(url_for("login"))
        if user["role"] != "admin":
            abort(403)
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_user():
    return {"me": current_user()}

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    genre = request.args.get("genre", "").strip()
    with db() as con:
        sql = "SELECT * FROM series WHERE 1=1"
        args = []
        if q:
            sql += " AND title LIKE ?"
            args.append(f"%{q}%")
        if genre:
            sql += " AND genre=?"
            args.append(genre)
        sql += " ORDER BY featured DESC, created_at DESC"
        series = con.execute(sql, args).fetchall()
        genres = con.execute("SELECT DISTINCT genre FROM series ORDER BY genre").fetchall()
    return render_template("index.html", series=series, genres=genres, q=q, genre=genre)

@app.route("/series/<int:series_id>")
def series_detail(series_id):
    with db() as con:
        item = con.execute("SELECT * FROM series WHERE id=?", (series_id,)).fetchone()
        if not item: abort(404)
        episodes = con.execute("SELECT * FROM episodes WHERE series_id=? ORDER BY season,episode_number", (series_id,)).fetchall()
        favorite = False
        if session.get("user_id"):
            favorite = con.execute("SELECT 1 FROM favorites WHERE user_id=? AND series_id=?",
                                   (session["user_id"], series_id)).fetchone() is not None
    return render_template("series.html", item=item, episodes=episodes, favorite=favorite)

@app.route("/watch/<int:episode_id>")
@login_required
def watch(episode_id):
    with db() as con:
        ep = con.execute("""SELECT e.*,s.title AS series_title,s.id AS series_id
                            FROM episodes e JOIN series s ON s.id=e.series_id WHERE e.id=?""",
                         (episode_id,)).fetchone()
        if not ep: abort(404)
        con.execute("""INSERT INTO watch_history(user_id,episode_id) VALUES(?,?)
                       ON CONFLICT(user_id,episode_id) DO UPDATE SET watched_at=CURRENT_TIMESTAMP""",
                    (session["user_id"], episode_id))
    return render_template("watch.html", ep=ep)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        if len(username) < 3 or len(password) < 8 or "@" not in email:
            flash("กรุณากรอกชื่อผู้ใช้ (อย่างน้อย 3 ตัวอักษร), อีเมล และรหัสผ่านอย่างน้อย 8 ตัว", "error")
        else:
            try:
                with db() as con:
                    con.execute("INSERT INTO users(username,email,password_hash) VALUES(?,?,?)",
                                (username,email,generate_password_hash(password)))
                flash("สมัครสมาชิกสำเร็จ เข้าสู่ระบบได้เลย", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("ชื่อผู้ใช้หรืออีเมลนี้ถูกใช้แล้ว", "error")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash("เข้าสู่ระบบสำเร็จ", "success")
            return redirect(url_for("admin") if user["role"] == "admin" else url_for("index"))
        flash("อีเมลหรือรหัสผ่านไม่ถูกต้อง", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    flash("ออกจากระบบแล้ว", "success")
    return redirect(url_for("index"))

@app.route("/account")
@login_required
def account():
    with db() as con:
        history = con.execute("""SELECT e.*,s.title AS series_title,s.id AS series_id, h.watched_at
            FROM watch_history h JOIN episodes e ON e.id=h.episode_id
            JOIN series s ON s.id=e.series_id WHERE h.user_id=?
            ORDER BY h.watched_at DESC LIMIT 30""", (session["user_id"],)).fetchall()
        favorites = con.execute("""SELECT s.* FROM favorites f JOIN series s ON s.id=f.series_id
            WHERE f.user_id=? ORDER BY s.title""", (session["user_id"],)).fetchall()
    return render_template("account.html", history=history, favorites=favorites)

@app.route("/favorite/<int:series_id>", methods=["POST"])
@login_required
def favorite(series_id):
    with db() as con:
        exists = con.execute("SELECT 1 FROM favorites WHERE user_id=? AND series_id=?",
                             (session["user_id"],series_id)).fetchone()
        if exists:
            con.execute("DELETE FROM favorites WHERE user_id=? AND series_id=?", (session["user_id"],series_id))
        else:
            con.execute("INSERT OR IGNORE INTO favorites(user_id,series_id) VALUES(?,?)", (session["user_id"],series_id))
    return redirect(url_for("series_detail", series_id=series_id))

def save_poster(file):
    if not file or not file.filename:
        return ""
    ext = file.filename.rsplit(".",1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_IMAGES:
        raise ValueError("รองรับไฟล์ภาพ PNG, JPG, WEBP หรือ GIF เท่านั้น")
    import uuid
    name = uuid.uuid4().hex + "." + ext
    file.save(UPLOAD_DIR / name)
    return "uploads/" + name

@app.route("/admin")
@admin_required
def admin():
    with db() as con:
        series = con.execute("""SELECT s.*,COUNT(e.id) AS episode_count FROM series s
                                LEFT JOIN episodes e ON e.series_id=s.id
                                GROUP BY s.id ORDER BY s.created_at DESC""").fetchall()
        users = con.execute("SELECT id,username,email,role,created_at FROM users ORDER BY created_at DESC").fetchall()
        stats = {
            "series": con.execute("SELECT COUNT(*) n FROM series").fetchone()["n"],
            "episodes": con.execute("SELECT COUNT(*) n FROM episodes").fetchone()["n"],
            "users": con.execute("SELECT COUNT(*) n FROM users").fetchone()["n"],
            "views": con.execute("SELECT COUNT(*) n FROM watch_history").fetchone()["n"]
        }
    return render_template("admin.html", series=series, users=users, stats=stats)

@app.route("/admin/series/new", methods=["GET","POST"])
@app.route("/admin/series/<int:series_id>/edit", methods=["GET","POST"])
@admin_required
def edit_series(series_id=None):
    with db() as con:
        item = con.execute("SELECT * FROM series WHERE id=?", (series_id,)).fetchone() if series_id else None
    if request.method == "POST":
        title = request.form.get("title","").strip()
        if not title:
            flash("กรุณาระบุชื่อซีรีส์", "error")
            return redirect(request.url)
        try:
            poster = save_poster(request.files.get("poster"))
        except ValueError as e:
            flash(str(e), "error")
            return redirect(request.url)
        values = (title, request.form.get("description",""), request.form.get("genre","ทั่วไป"),
                  request.form.get("year") or None, poster or (item["poster"] if item else ""),
                  1 if request.form.get("featured") else 0)
        with db() as con:
            if item:
                con.execute("""UPDATE series SET title=?,description=?,genre=?,year=?,poster=?,featured=? WHERE id=?""",
                            values + (series_id,))
            else:
                con.execute("""INSERT INTO series(title,description,genre,year,poster,featured)
                               VALUES(?,?,?,?,?,?)""", values)
        flash("บันทึกข้อมูลซีรีส์แล้ว", "success")
        return redirect(url_for("admin"))
    return render_template("series_form.html", item=item)

@app.route("/admin/series/<int:series_id>/delete", methods=["POST"])
@admin_required
def delete_series(series_id):
    with db() as con:
        con.execute("DELETE FROM series WHERE id=?", (series_id,))
    flash("ลบซีรีส์แล้ว", "success")
    return redirect(url_for("admin"))

@app.route("/admin/series/<int:series_id>/episodes", methods=["GET","POST"])
@admin_required
def manage_episodes(series_id):
    with db() as con:
        item = con.execute("SELECT * FROM series WHERE id=?", (series_id,)).fetchone()
        if not item: abort(404)
        if request.method == "POST":
            con.execute("""INSERT INTO episodes(series_id,season,episode_number,title,video_url,duration)
                VALUES(?,?,?,?,?,?)""",
                (series_id, request.form.get("season",1), request.form.get("episode_number",1),
                 request.form.get("title","ตอนใหม่"), request.form.get("video_url",""),
                 request.form.get("duration","")))
            flash("เพิ่มตอนแล้ว", "success")
            return redirect(url_for("manage_episodes", series_id=series_id))
        episodes = con.execute("SELECT * FROM episodes WHERE series_id=? ORDER BY season,episode_number",
                               (series_id,)).fetchall()
    return render_template("episodes.html", item=item, episodes=episodes)

@app.route("/admin/episodes/<int:episode_id>/delete", methods=["POST"])
@admin_required
def delete_episode(episode_id):
    with db() as con:
        row = con.execute("SELECT series_id FROM episodes WHERE id=?", (episode_id,)).fetchone()
        if row:
            sid = row["series_id"]
            con.execute("DELETE FROM episodes WHERE id=?", (episode_id,))
            return redirect(url_for("manage_episodes", series_id=sid))
    return redirect(url_for("admin"))

@app.route("/admin/users/<int:user_id>/role", methods=["POST"])
@admin_required
def change_role(user_id):
    role = request.form.get("role")
    if role not in ("admin","member") or user_id == session["user_id"]:
        flash("ไม่สามารถเปลี่ยนบทบาทนี้ได้", "error")
    else:
        with db() as con:
            con.execute("UPDATE users SET role=? WHERE id=?", (role,user_id))
        flash("อัปเดตสิทธิ์สมาชิกแล้ว", "success")
    return redirect(url_for("admin"))

@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", code=403, message="คุณไม่มีสิทธิ์เข้าถึงหน้านี้"), 403

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="ไม่พบหน้าที่ต้องการ"), 404

init_db()
if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG","0") == "1", host="0.0.0.0", port=int(os.environ.get("PORT",5000)))
