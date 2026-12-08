import os

from google import genai
from google.genai import errors, types

VARSAYILAN_MODEL = "gemini-3.5-flash-lite"

OZET_TALIMATI = (
    "Sen öğrencilere yardım eden bir çalışma asistanısın. "
    "Sana verilen ders notunu Türkçe özetle. "
    "En önemli 3-5 noktayı kısa maddeler hâlinde yaz ve her maddeye '- ' ile başla. "
    "Giriş cümlesi yazma, sadece maddeleri yaz. "
    "Markdown kullanma: yıldız (*) veya başlık işareti (#) yazma. "
    "Notta olmayan bilgi ekleme."
)

_istemci = None


class AIHatasi(Exception):
    """Kullanıcıya gösterilecek, yapay zekâyla ilgili hata."""


def _istemci_getir():
    global _istemci
    if _istemci is None:
        try:
            _istemci = genai.Client(http_options=types.HttpOptions(timeout=60_000))  
        except ValueError:
            raise AIHatasi("API anahtarı bulunamadı. .env dosyasına GEMINI_API_KEY ekle.")
    return _istemci


def ozetle(metin):
    model = os.environ.get("GEMINI_MODEL", VARSAYILAN_MODEL)
    try:
        yanit = _istemci_getir().models.generate_content(
            model=model,
            contents=metin,
             config=types.GenerateContentConfig(
            system_instruction=OZET_TALIMATI,
            thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
            ),
        )
    except errors.APIError as hata:
        if hata.code == 429:
            raise AIHatasi("Ücretsiz kullanım limiti doldu. Biraz bekleyip tekrar dene.")
        if hata.code == 404:
            raise AIHatasi(f"'{model}' adında bir model bulunamadı. .env'deki GEMINI_MODEL'i kontrol et.")
        raise AIHatasi(f"Yapay zekâ servisi hata verdi (kod {hata.code}): {hata.message}")
    except Exception:
        raise AIHatasi("Yapay zekâya ulaşılamadı ya da cevap çok uzun sürdü. Tekrar dene.")

    ozet = (yanit.text or "").strip()
    if not ozet:
        raise AIHatasi("Yapay zekâ bu not için özet üretemedi.")
    return ozet


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    ornek = (
        "Fotosentez, bitkilerin güneş ışığını kullanarak karbondioksit ve sudan "
        "glikoz ve oksijen üretmesidir. Kloroplastlarda gerçekleşir. Işığa bağımlı "
        "tepkimeler tilakoit zarında, Calvin döngüsü ise stromada olur."
    )
    print(ozetle(ornek))