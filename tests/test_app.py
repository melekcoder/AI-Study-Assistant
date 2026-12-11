import app as uygulama
import ai


def ders_ve_not_ekle(client):
    """Testlerde sık lazım olan hazırlık: 1 ders ve o derse 1 not."""
    client.post("/derslerim", data={"name": "Biyoloji", "instructor": "", "progress": "40"})
    client.post("/ders/1", data={"title": "Fotosentez",
                                 "content": "Bitkiler ışıkla glikoz üretir."})


# ---------------------------------------------------------------- giriş ve kayıt

def test_ana_sayfa_acilir(client):
    cevap = client.get("/")
    assert cevap.status_code == 200


def test_giris_yapmadan_dashboard_acilmaz(client):
    cevap = client.get("/dashboard")
    assert cevap.status_code == 302                  # 302 = başka sayfaya yönlendir
    assert "/login" in cevap.headers["Location"]


def test_kayit_ve_giris(giris):
    cevap = giris.get("/dashboard")
    assert cevap.status_code == 200
    assert "melek" in cevap.get_data(as_text=True)


def test_yanlis_sifreyle_giris_yapilamaz(client):
    client.post("/register", data={
        "username": "melek", "email": "melek@ornek.com",
        "password": "sifre123", "confirm_password": "sifre123"})
    cevap = client.post("/login", data={"email": "melek@ornek.com", "password": "yanlis"})
    assert "E-posta veya şifre hatalı." in cevap.get_data(as_text=True)


# ---------------------------------------------------------------- dersler ve notlar

def test_ders_ekleme(giris):
    giris.post("/derslerim", data={"name": "Fizik", "instructor": "", "progress": "10"})
    cevap = giris.get("/derslerim")
    assert "Fizik" in cevap.get_data(as_text=True)


# ---------------------------------------------------------------- yapay zekâ (sahte)

def test_not_ozetleme(giris, monkeypatch):
    ders_ve_not_ekle(giris)
    monkeypatch.setattr(ai, "ozetle", lambda metin: "- Sahte özet maddesi")

    giris.post("/not/1/ozetle")

    cevap = giris.get("/ders/1")
    assert "Sahte özet maddesi" in cevap.get_data(as_text=True)


def test_yapay_zeka_hatasi_mesaj_olarak_gosterilir(giris, monkeypatch):
    ders_ve_not_ekle(giris)

    def hata_veren_ozetle(metin):
        raise ai.AIHatasi("Ücretsiz kullanım limiti doldu.")

    monkeypatch.setattr(ai, "ozetle", hata_veren_ozetle)

    cevap = giris.post("/not/1/ozetle", follow_redirects=True)
    assert "Ücretsiz kullanım limiti doldu." in cevap.get_data(as_text=True)


# ---------------------------------------------------------------- güvenlik

def test_csrf_kodu_olmayan_form_reddedilir(client):
    uygulama.app.config["WTF_CSRF_ENABLED"] = True   # bu testte korumayı aç
    cevap = client.post("/login", data={"email": "a@a.com", "password": "x"})
    assert cevap.status_code == 400