import os
import sys

import pytest

# Proje klasörünü import yoluna ekle (testler tests/ alt klasöründe duruyor)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as uygulama  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Her test için boş, geçici bir veritabanıyla çalışan bir test tarayıcısı."""
    monkeypatch.setattr(uygulama, "DB_YOLU", str(tmp_path / "test.db"))
    uygulama.init_db()
    uygulama.app.config["TESTING"] = True
    uygulama.app.config["WTF_CSRF_ENABLED"] = False
    with uygulama.app.test_client() as test_tarayicisi:
        yield test_tarayicisi
    uygulama.app.config["WTF_CSRF_ENABLED"] = True


@pytest.fixture
def giris(client):
    """Kayıt olmuş ve giriş yapmış bir kullanıcıyla test tarayıcısı."""
    client.post("/register", data={
        "username": "melek", "email": "melek@ornek.com",
        "password": "sifre123", "confirm_password": "sifre123"})
    client.post("/login", data={"email": "melek@ornek.com", "password": "sifre123"})
    return client