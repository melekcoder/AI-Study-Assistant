import os
import secrets
import sqlite3
from functools import wraps

from flask import (Flask, render_template, request, redirect,
                   url_for, session, abort, g, flash)
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect

import ai

load_dotenv()

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
csrf = CSRFProtect(app)
DB_YOLU = os.path.join(app.root_path, "database.db")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_YOLU)
        g.db.row_factory = sqlite3.Row  # sütunlara isimle erişmek için
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(hata=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with app.app_context():
        baglanti = get_db()
        with open(os.path.join(app.root_path, "schema.sql"), encoding="utf-8") as f:
            baglanti.executescript(f.read())
        baglanti.commit()


init_db()
def login_required(view):
    """Giriş yapmamış kullanıcıyı login sayfasına gönderir."""
    @wraps(view)
    def sarmalanmis(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return sarmalanmis


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    kullanici_adi = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    sifre = request.form.get("password", "")
    sifre_tekrar = request.form.get("confirm_password", "")

    if not kullanici_adi or not email or not sifre:
        return render_template("register.html", hata="Tüm alanları doldur.")
    if len(sifre) < 6:
        return render_template("register.html",
                               hata="Şifre en az 6 karakter olmalı.")
    if sifre != sifre_tekrar:
        return render_template("register.html", hata="Şifreler eşleşmiyor.")

    baglanti = get_db()
    try:
        baglanti.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (kullanici_adi, email, generate_password_hash(sifre)),
        )
        baglanti.commit()
    except sqlite3.IntegrityError:
      
        return render_template(
            "register.html",
            hata="Bu kullanıcı adı veya e-posta zaten kayıtlı.")
    return redirect(url_for("login", kayit="ok"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        basari = "Kayıt başarılı, şimdi giriş yapabilirsin." \
            if request.args.get("kayit") == "ok" else None
        return render_template("login.html", basari=basari)

    email = request.form.get("email", "").strip().lower()
    sifre = request.form.get("password", "")

    baglanti = get_db()
    kullanici = baglanti.execute(
        "SELECT * FROM users WHERE email = ?", (email,)).fetchone()

  
    if kullanici is None or not check_password_hash(
            kullanici["password_hash"], sifre):
        return render_template("login.html",
                               hata="E-posta veya şifre hatalı.")

    session.clear()
    session["user_id"] = kullanici["id"]
    session["username"] = kullanici["username"]
    return redirect(url_for("dashboard"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    baglanti = get_db()

    # Kutular: ders sayısı ve ortalama ilerleme
    ozet = baglanti.execute(
        """
        SELECT COUNT(*) AS ders_sayisi,
               COALESCE(ROUND(AVG(progress)), 0) AS ort_ilerleme
        FROM courses
        WHERE user_id = ?
        """,
        (user_id,)).fetchone()

    # Kutu: toplam not sayısı
    not_sayisi = baglanti.execute(
        "SELECT COUNT(*) FROM notes WHERE user_id = ?",
        (user_id,)).fetchone()[0]

    ozet_sayisi = baglanti.execute(
        "SELECT COUNT(summary) FROM notes WHERE user_id = ?",
        (user_id,)).fetchone()[0]
    
    # Tablo: en son çalışılan 5 ders
    son_dersler = baglanti.execute(
        """
        SELECT c.id, c.name, c.progress,
               COUNT(n.id) AS not_sayisi,
               datetime(MAX(n.created_at), 'localtime') AS son_not
        FROM courses c
        LEFT JOIN notes n ON n.course_id = c.id
        WHERE c.user_id = ?
        GROUP BY c.id
        ORDER BY COALESCE(MAX(n.created_at), c.created_at) DESC, c.id DESC
        LIMIT 5
        """,
        (user_id,)).fetchall()

    istatistikler = {
        "aktif_ders": ozet["ders_sayisi"],
        "toplam_not": not_sayisi,
        "ai_ozet": ozet_sayisi,
        "ort_ilerleme": int(ozet["ort_ilerleme"]),
    }
    return render_template("dashboard.html", istatistik=istatistikler,
                           dersler=son_dersler,
                           kullanici_adi=session["username"])
def dersleri_getir(user_id):
    """Giriş yapan kullanıcının derslerini, not sayısıyla birlikte getirir."""
    baglanti = get_db()
    satirlar = baglanti.execute(
        """
        SELECT c.id, c.name, c.instructor, c.progress,
               COUNT(n.id) AS not_sayisi
        FROM courses c
        LEFT JOIN notes n ON n.course_id = c.id
        WHERE c.user_id = ?
        GROUP BY c.id
        ORDER BY c.created_at DESC, c.id DESC
        """,
        (user_id,),
    ).fetchall()
    return satirlar


@app.route("/derslerim", methods=["GET", "POST"])
@login_required
def derslerim():
    user_id = session["user_id"]
    hata = None

    if request.method == "POST":
        ad = request.form.get("name", "").strip()
        hoca = request.form.get("instructor", "").strip()
        ilerleme_metni = request.form.get("progress", "0").strip() or "0"

        if not ad:
            hata = "Ders adı boş olamaz."
        elif len(ad) > 100:
            hata = "Ders adı en fazla 100 karakter olabilir."
        elif not ilerleme_metni.isdigit() or not 0 <= int(ilerleme_metni) <= 100:
            hata = "İlerleme 0 ile 100 arasında bir sayı olmalı."
        else:
            baglanti = get_db()
            baglanti.execute(
                "INSERT INTO courses (user_id, name, instructor, progress) "
                "VALUES (?, ?, ?, ?)",
                (user_id, ad, hoca or None, int(ilerleme_metni)),
            )
            baglanti.commit()
            return redirect(url_for("derslerim"))

    return render_template("derslerim.html",
                           tum_dersler=dersleri_getir(user_id), hata=hata)



@app.route("/ders_sil/<int:ders_id>", methods=["POST"])
@login_required
def ders_sil(ders_id):
    user_id = session["user_id"]
    baglanti = get_db()
    baglanti.execute(
        "DELETE FROM courses WHERE id = ? AND user_id = ?",
        (ders_id, user_id))
    baglanti.commit()
    return redirect(url_for("derslerim"))


BASLIK_MAX = 150
ICERIK_MAX = 20000  


def ders_getir(ders_id, user_id):
    baglanti = get_db()
    ders = baglanti.execute(
        "SELECT * FROM courses WHERE id = ? AND user_id = ?",
        (ders_id, user_id)).fetchone()
    return ders


def not_getir(not_id, user_id):
    baglanti = get_db()
    satir = baglanti.execute(
        "SELECT * FROM notes WHERE id = ? AND user_id = ?",
        (not_id, user_id)).fetchone()
    return satir


def not_dogrula(baslik, icerik):
    """Hata mesajı döndürür, sorun yoksa None."""
    if not baslik:
        return "Not başlığı boş olamaz."
    if len(baslik) > BASLIK_MAX:
        return f"Başlık en fazla {BASLIK_MAX} karakter olabilir."
    if len(icerik) > ICERIK_MAX:
        return f"Not içeriği en fazla {ICERIK_MAX} karakter olabilir."
    return None


@app.route("/ders/<int:ders_id>", methods=["GET", "POST"])
@login_required
def ders_detay(ders_id):
    user_id = session["user_id"]
    ders = ders_getir(ders_id, user_id)
    if ders is None:
        abort(404)

    hata = None
    if request.method == "POST":
        baslik = request.form.get("title", "").strip()
        icerik = request.form.get("content", "").strip()
        hata = not_dogrula(baslik, icerik)
        if hata is None:
            baglanti = get_db()
            baglanti.execute(
                "INSERT INTO notes (user_id, course_id, title, content) "
                "VALUES (?, ?, ?, ?)",
                (user_id, ders_id, baslik, icerik))
            baglanti.commit()
            return redirect(url_for("ders_detay", ders_id=ders_id))

    baglanti = get_db()
    notlar = baglanti.execute(
        """
        SELECT id, title, content, summary, questions,
               datetime(created_at, 'localtime') AS tarih
        FROM notes
        WHERE course_id = ? AND user_id = ?
        ORDER BY created_at DESC, id DESC
        """,
        (ders_id, user_id)).fetchall()

    acik_not = request.args.get("acik", type=int)
    return render_template("ders_detay.html", ders=ders, notlar=notlar,
                           hata=hata, acik_not=acik_not)


@app.route("/not/<int:not_id>/duzenle", methods=["GET", "POST"])
@login_required
def not_duzenle(not_id):
    user_id = session["user_id"]
    kayit = not_getir(not_id, user_id)
    if kayit is None:
        abort(404)

    hata = None
    baslik, icerik = kayit["title"], kayit["content"] or ""

    if request.method == "POST":
        baslik = request.form.get("title", "").strip()
        icerik = request.form.get("content", "").strip()
        hata = not_dogrula(baslik, icerik)
        if hata is None:
            baglanti = get_db()
            baglanti.execute(
             "UPDATE notes SET title = ?, content = ?, summary = NULL, questions = NULL "
                "WHERE id = ? AND user_id = ?",
                (baslik, icerik, not_id, user_id))
            baglanti.commit()
            return redirect(url_for("ders_detay", ders_id=kayit["course_id"]))

    ders = ders_getir(kayit["course_id"], user_id)
    return render_template("not_duzenle.html", ders=ders, not_id=not_id,
                           baslik=baslik, icerik=icerik, hata=hata)


@app.route("/not/<int:not_id>/sil", methods=["POST"])
@login_required
def not_sil(not_id):
    user_id = session["user_id"]
    kayit = not_getir(not_id, user_id)
    if kayit is None:
        abort(404)
    baglanti = get_db()
    baglanti.execute("DELETE FROM notes WHERE id = ? AND user_id = ?",
                     (not_id, user_id))
    baglanti.commit()
    return redirect(url_for("ders_detay", ders_id=kayit["course_id"]))

@app.route("/not/<int:not_id>/ozetle", methods=["POST"])
@login_required
def not_ozetle(not_id):
    user_id = session["user_id"]
    kayit = not_getir(not_id, user_id)
    if kayit is None:
        abort(404)

    icerik = (kayit["content"] or "").strip()
    if not icerik:
        flash("Bu notun içeriği boş, özetlenecek bir şey yok.")
    else:
        try:
            ozet = ai.ozetle(f"Başlık: {kayit['title']}\n\n{icerik}")
            baglanti = get_db()
            baglanti.execute(
                "UPDATE notes SET summary = ? WHERE id = ? AND user_id = ?",
                (ozet, not_id, user_id))
            baglanti.commit()
        except ai.AIHatasi as hata:
            flash(str(hata))

    return redirect(url_for("ders_detay", ders_id=kayit["course_id"],
                            acik=not_id, _anchor=f"not-{not_id}"))



@app.route("/not/<int:not_id>/sorular", methods=["POST"])
@login_required
def not_soru_uret(not_id):
    user_id = session["user_id"]
    kayit = not_getir(not_id, user_id)
    if kayit is None:
        abort(404)

    icerik = (kayit["content"] or "").strip()
    if not icerik:
        flash("Bu notun içeriği boş, soru hazırlanacak bir şey yok.")
    else:
        try:
            sorular = ai.soru_uret(f"Başlık: {kayit['title']}\n\n{icerik}")
            baglanti = get_db()
            baglanti.execute(
                "UPDATE notes SET questions = ? WHERE id = ? AND user_id = ?",
                (sorular, not_id, user_id))
            baglanti.commit()
        except ai.AIHatasi as hata:
            flash(str(hata))

    return redirect(url_for("ders_detay", ders_id=kayit["course_id"],
                            acik=not_id, _anchor=f"not-{not_id}"))

@app.route("/ai_sohbet", methods=["GET", "POST"])
@login_required
def ai_sohbet():
    user_id = session["user_id"]
    baglanti = get_db()

    if request.method == "POST":
        soru = request.form.get("soru", "").strip()
        if not soru:
            flash("Boş mesaj gönderilemez.")
        elif len(soru) > 2000:
            flash("Mesaj en fazla 2000 karakter olabilir.")
        else:
            # Yapay zekâ önceki konuşmayı hatırlasın diye son 10 mesajı da gönderiyoruz
            son_mesajlar = baglanti.execute(
                """
                SELECT role, content FROM (
                    SELECT id, role, content FROM messages
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT 10
                )
                ORDER BY id
                """,
                (user_id,)).fetchall()
            gecmis = [dict(m) for m in son_mesajlar]
            gecmis.append({"role": "user", "content": soru})

            try:
                cevap = ai.sohbet(gecmis)
                baglanti.execute(
                    "INSERT INTO messages (user_id, role, content) VALUES (?, 'user', ?)",
                    (user_id, soru))
                baglanti.execute(
                    "INSERT INTO messages (user_id, role, content) VALUES (?, 'model', ?)",
                    (user_id, cevap))
                baglanti.commit()
            except ai.AIHatasi as hata:
                flash(str(hata))

        return redirect(url_for("ai_sohbet"))

    mesajlar = baglanti.execute(
        "SELECT role, content FROM messages WHERE user_id = ? ORDER BY id",
        (user_id,)).fetchall()
    return render_template("ai_sohbet.html", mesajlar=mesajlar)


@app.route("/ai_sohbet/temizle", methods=["POST"])
@login_required
def sohbet_temizle():
    baglanti = get_db()
    baglanti.execute("DELETE FROM messages WHERE user_id = ?", (session["user_id"],))
    baglanti.commit()
    return redirect(url_for("ai_sohbet"))

if __name__ == "__main__":
    debug_modu = os.environ.get("FLASK_DEBUG") == "1"
    app.run(debug=debug_modu)
