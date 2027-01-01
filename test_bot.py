import io
import json
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from unittest import mock

import bot

AYAR = json.loads((bot.KLASOR / "ayarlar.json").read_text(encoding="utf-8"))
SIMDI = datetime.now(timezone.utc)


def yorum(id="1", metin="Fiyatı nedir?", **k):
    return bot.Yorum(id, metin, "ali", k.pop("tarih", SIMDI), **k)


class Sahte:
    ad = "sahte"

    def __init__(self, *yorumlar, hata=None):
        self.liste, self.hata, self.giden = yorumlar, hata, []

    def yorumlar(self):
        return iter(self.liste)

    def yanitla(self, id, metin):
        self.giden.append(id)
        if self.hata:
            raise self.hata


def http(kod):
    return urllib.error.HTTPError("u", kod, "x", {}, io.BytesIO(b"hata"))


class Kurallar(unittest.TestCase):
    def sonuc(self, metin):
        return bot.karar(yorum(metin=metin), AYAR)[0]

    def test_turkce(self):
        for m in ["FİYATI NEDİR", "fiyat?", "Kaç TL", "KAÇ PARA", "ÇOK GÜZEL", "TEŞEKKÜRLER", "bayildim", "sa"]:
            self.assertEqual(self.sonuc(m), "yanit", m)

    def test_yok(self):
        for m in ["", "yarın hava nasıl", "saat kaçta", "🔥"]:
            self.assertEqual(self.sonuc(m), "yok", m)

    def test_sikayet_once_gelir(self):
        self.assertEqual(self.sonuc("Harika! Ürün hâlâ gelmedi, fiyatı da yüksek"), "insan")
        self.assertEqual(self.sonuc("ŞİKAYETÇİYİM"), "insan")


class Tur(unittest.TestCase):
    def setUp(self):
        self.db = bot.db_ac(":memory:")
        self.addCleanup(self.db.close)
        for akis in ("stdout", "stderr"):
            m = mock.patch(f"sys.{akis}", io.StringIO())
            m.start()
            self.addCleanup(m.stop)

    def tur(self, p, gonder=True, ayar=AYAR):
        return bot.tur(p, ayar, self.db, gonder, bekle=lambda s: None)

    def test_deneme_gondermez(self):
        p = Sahte(yorum())
        self.assertEqual(self.tur(p, gonder=False), 1)
        self.assertEqual(p.giden, [])
        self.tur(p)
        self.assertEqual(p.giden, ["1"])

    def test_iki_kez_yanitlamaz(self):
        p = Sahte(yorum())
        self.tur(p); self.tur(p)
        self.assertEqual(p.giden, ["1"])

    def test_atlar(self):
        p = Sahte(yorum("1", kendi=True), yorum("2", yanitli=True),
                  yorum("3", tarih=SIMDI - timedelta(days=3)), yorum("4", "berbat fiyat"))
        self.tur(p)
        self.assertEqual(p.giden, [])

    def test_sinir(self):
        p = Sahte(*[yorum(str(i)) for i in range(5)])
        self.tur(p, ayar={**AYAR, "tur_basina_azami": 2})
        self.assertEqual(len(p.giden), 2)

    def test_ret_uc_kez_denenir(self):
        p = Sahte(yorum())
        for _ in range(5):
            p.hata = http(400)
            self.tur(p)
        self.assertEqual(len(p.giden), 3)

    def test_belirsiz_tekrarlanmaz(self):
        for hata in (TimeoutError(), http(503)):
            self.db.execute("DELETE FROM yorum")
            p = Sahte(yorum(), hata=hata)
            self.tur(p); self.tur(p)
            self.assertEqual(len(p.giden), 1)


class Platformlar(unittest.TestCase):
    """Gerçek istek katmanını sahte HTTP yanıtlarıyla çalıştırır."""

    def calistir(self, platform, yanitlar):
        self.istekler = []

        def ac(r, timeout):
            self.istekler.append(r)
            for parca, veri in yanitlar:
                if parca in r.full_url:
                    return io.BytesIO(json.dumps(veri).encode())
            self.fail(r.full_url)

        with mock.patch("urllib.request.urlopen", ac):
            sonuc = list(platform.yorumlar())
            platform.yanitla("c1", "Merhaba & hoş")
        for r in self.istekler:
            self.assertNotIn("GIZLI", r.full_url)
        return sonuc, self.istekler[-1]

    def test_instagram(self):
        z = "2027-01-01T10:00:00+0000"
        s, r = self.calistir(bot.Instagram("9", "GIZLI"), [
            ("/9/media", {"data": [{"id": "m1"}]}),
            ("/c1/replies", {"id": "r"}),
            ("after=X", {"data": [{"id": "c3", "text": "b", "username": "can", "timestamp": z}]}),
            ("/m1/comments", {"data": [
                {"id": "c1", "text": "a", "username": "ali", "timestamp": z},
                {"id": "c2", "text": "a", "username": "ayse", "timestamp": z,
                 "replies": {"data": [{"username": "ben"}]}}],
                "paging": {"cursors": {"after": "X"}, "next": "https://x"}}),
            ("/9?", {"username": "ben"})])
        self.assertEqual([(y.id, y.yanitli) for y in s], [("c1", False), ("c2", True), ("c3", False)])
        self.assertEqual((r.get_method(), r.data), ("POST", b"message=Merhaba+%26+ho%C5%9F"))

    def test_facebook(self):
        s, r = self.calistir(bot.Facebook("9", "GIZLI"), [
            ("/9/posts", {"data": [{"id": "p1"}]}),
            ("/p1/comments", {"data": [
                {"id": "c1", "message": "a", "created_time": "2027-01-01T10:00:00+0000"},
                {"id": "c2", "message": "a", "from": {"id": "9", "name": "Sayfa"},
                 "created_time": "2027-01-01T10:00:00+0000"}]}),
            ("/c1/comments", {"id": "r"})])
        self.assertEqual([y.kendi for y in s], [False, True])
        self.assertEqual(r.get_method(), "POST")

    def test_youtube(self):
        def sn(k):
            return {"textDisplay": "a", "authorDisplayName": "@ali",
                    "authorChannelId": {"value": k}, "publishedAt": "2027-01-01T10:00:00Z"}
        s, r = self.calistir(bot.YouTube("UC", "i", "GIZLI", "GIZLI"), [
            ("/token", {"access_token": "GIZLI"}),
            ("/commentThreads", {"items": [
                {"snippet": {"topLevelComment": {"id": "c1", "snippet": sn("X")}}},
                {"snippet": {"topLevelComment": {"id": "c2", "snippet": sn("X")}},
                 "replies": {"comments": [{"snippet": sn("UC")}]}}]}),
            ("/comments?", {"id": "r"})])
        self.assertEqual([y.yanitli for y in s], [False, True])
        self.assertEqual(json.loads(r.data)["snippet"]["parentId"], "c1")


if __name__ == "__main__":
    unittest.main()
