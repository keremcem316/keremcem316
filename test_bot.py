import io
import json
import os
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from http.client import IncompleteRead
from pathlib import Path
from unittest import mock

import bot

AYAR = json.loads((bot.KLASOR / "ayarlar.json").read_text(encoding="utf-8"))
AYAR["etiketle"]["sahte"] = True
SIMDI = datetime.now(timezone.utc)


def yorum(id="1", metin="Fiyatı nedir?", **k):
    return bot.Yorum(id, metin, "ali", k.pop("tarih", SIMDI), **k)


class Sahte:
    ad = "sahte"

    def __init__(self, *yorumlar, hata=None):
        self.liste, self.hata, self.giden = yorumlar, hata, []
        self.olaylar, self.begeni_hatasi = [], None

    def yorumlar(self):
        return iter(self.liste)

    def begen(self, id):
        self.olaylar.append("begen")
        if self.begeni_hatasi:
            raise self.begeni_hatasi

    def yanitla(self, id, metin):
        self.olaylar.append("yanit")
        self.giden.append(id)
        if self.hata:
            raise self.hata


def http(kod):
    return urllib.error.HTTPError("u", kod, "x", {}, io.BytesIO(b"hata"))


class Kurallar(unittest.TestCase):
    def sonuc(self, metin):
        return bot.karar(yorum(metin=metin), AYAR, bot.Sira())

    def test_turkce(self):
        for m in ["FİYATI NEDİR", "fiyat?", "Kaç TL", "KAÇ PARA", "ÇOK GÜZEL", "TEŞEKKÜRLER", "bayildim", "sa"]:
            self.assertGreater(len(self.sonuc(m)), 5, m)

    def test_kuralsiz_yoruma_emoji(self):
        for m in ["", "yarın hava nasıl", "saat kaçta", "🔥"]:
            self.assertTrue(self.sonuc(m).endswith("🌸"), m)
        self.assertTrue(self.sonuc("x" * 39).endswith("🌸"))
        self.assertTrue(self.sonuc("x" * 40).endswith("👍"))

    def test_metnin_sonuna_emoji(self):
        self.assertTrue(self.sonuc("Harika").endswith(" 🌸"))
        self.assertTrue(self.sonuc("Harika bir video olmuş, her bölümü merakla bekliyorum").endswith(" 👍"))

    def test_her_yorumda_degisir(self):
        for kural in AYAR["kurallar"]:
            n = len(kural["yanitlar"])
            self.assertGreater(n, 1)
            sira = bot.Sira()
            m = kural["kelimeler"][0].rstrip("=") + " " + "x" * 60  # ek cümle almaz
            cevap = [bot.karar(yorum(metin=m), AYAR, sira).rsplit(" ", 1)[0] for _ in range(n + 1)]
            self.assertEqual(len(set(cevap)), n)
            self.assertEqual(cevap[0], cevap[n])

    def test_emoji_her_yorumda_degisir(self):
        for metin, liste in (("a", AYAR["kisa_emojiler"]), ("x" * 60, AYAR["uzun_emojiler"])):
            sira = bot.Sira()
            self.assertEqual([bot.karar(yorum(metin=metin), AYAR, sira)[-1] for _ in liste], liste)

    def test_etiket(self):
        y = yorum(metin="x" * 60, etiket="@ali")
        self.assertEqual(bot.karar(y, AYAR, bot.Sira()), "@ali 👍")

    def test_ek_cumle_saati(self):
        def k(saat, dakika, metin="a"):  # Türkiye saati
            t = datetime(2027, 1, 1, saat - 3, dakika, 30, tzinfo=timezone.utc)
            return bot.karar(yorum(metin=metin, tarih=t), AYAR, bot.Sira())
        for s in [(18, 0), (19, 30), (20, 45)]:
            self.assertEqual(k(*s), "Takipte kalın 🌸", s)
        for s in [(10, 0), (17, 59), (20, 46), (23, 0)]:
            self.assertEqual(k(*s), "🌸", s)
        self.assertEqual(k(10, 0, "Harika"), "Güzel yorumlarınız için teşekkür ederim 🌸")

    def test_60_karakterin_altina_ek_cumle(self):
        aksam = datetime(2027, 1, 1, 16, 0, tzinfo=timezone.utc)  # Türkiye 19:00

        def k(metin):
            return bot.karar(yorum(metin=metin, tarih=aksam), AYAR, bot.Sira())
        self.assertEqual(k("x" * 59), "Takipte kalın 👍")
        self.assertEqual(k("x" * 60), "👍")
        self.assertEqual(k("Harika"), "Güzel yorumlarınız için teşekkür ederim. Takipte kalın 🌸")
        self.assertEqual(k("Harika " + "x" * 60), "Güzel yorumlarınız için teşekkür ederim 👍")
        self.assertNotIn("Takipte kalın", k("İş birliği yapalım"))
        self.assertIsNone(k("berbat"))

    def test_sikayet_once_gelir(self):
        self.assertIsNone(self.sonuc("Harika! Ürün hâlâ gelmedi, fiyatı da yüksek"))
        for m in ["ŞİKAYETÇİYİM", "Çok reklam var", "ÇOK SIKICI", "Hiç beğenmedim"]:
            self.assertIsNone(self.sonuc(m), m)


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
        self.assertEqual(p.olaylar, [])
        self.tur(p)
        self.assertEqual(p.giden, ["1"])

    def test_iki_kez_yanitlamaz(self):
        p = Sahte(yorum())
        self.tur(p); self.tur(p)
        self.assertEqual(p.giden, ["1"])

    def test_sira_turlar_arasi_surer(self):
        def metinler():
            return [m for (m,) in self.db.execute("SELECT yanit FROM yorum ORDER BY id")]
        uzun = "Harika " + "x" * 60
        self.tur(Sahte(yorum("1", uzun)), gonder=False)  # deneme sırayı ilerletmez
        self.tur(Sahte(yorum("1", uzun), yorum("2", uzun)))
        self.tur(Sahte(yorum("3", uzun)))
        self.assertEqual(len(set(metinler())), 3)
        self.assertTrue(metinler()[0].startswith("Güzel yorumlarınız"))

    def test_etiket_kapatilabilir(self):
        for acik in (True, False):
            self.db.execute("DELETE FROM yorum")
            self.tur(Sahte(yorum(etiket="@ali")), ayar={**AYAR, "etiketle": {"sahte": acik}})
            yanit, = self.db.execute("SELECT yanit FROM yorum").fetchone()
            self.assertEqual(yanit.startswith("@ali "), acik)

    def test_atlar(self):
        p = Sahte(yorum("1", kendi=True), yorum("2", yanitli=True),
                  yorum("3", tarih=SIMDI - timedelta(days=3)), yorum("4", "berbat fiyat"))
        self.tur(p)
        self.assertEqual(p.olaylar, [])

    def test_once_begenir(self):
        p = Sahte(yorum())
        self.tur(p)
        self.assertEqual(p.olaylar, ["begen", "yanit"])

    def test_begeni_hatasi_yaniti_engellemez(self):
        for hata in (http(403), TimeoutError()):
            self.db.execute("DELETE FROM yorum")
            p = Sahte(yorum())
            p.begeni_hatasi = hata
            self.tur(p)
            self.assertEqual(p.giden, ["1"])

    def test_begenisiz_platform(self):
        p = Sahte(yorum())
        p.begen = None
        self.tur(p)
        self.assertEqual(p.olaylar, ["yanit"])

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


class Altyapi(unittest.TestCase):
    def test_kopan_baglanti(self):
        with mock.patch("urllib.request.urlopen", side_effect=IncompleteRead(b"")):
            self.assertRaises(OSError, bot.istek, "https://x")

    def test_not_defteri_env(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {}, clear=True):
            yol = Path(d) / ".env"
            yol.write_bytes("\ufeffFB_PAGE_ID=9\r\n# not\r\nFB_PAGE_TOKEN= a=b \r\n".encode())
            bot.env_yukle(yol)
            self.assertEqual(dict(os.environ), {"FB_PAGE_ID": "9", "FB_PAGE_TOKEN": "a=b"})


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
            if platform.begen:
                platform.begen("c1")
            platform.yanitla("c1", "Merhaba & hoş")
        for r in self.istekler:
            self.assertNotIn("GIZLI", r.full_url)
        return sonuc, self.istekler[-1]

    def test_instagram(self):
        z = "2027-01-01T10:00:00+0000"
        s, r = self.calistir(bot.Instagram("9", "GIZLI"), [
            ("/9/media", {"data": [{"id": "m1"}]}),
            ("/c1/replies", {"id": "r"}),
            ("/9/likes", {"success": True}),
            ("after=X", {"data": [{"id": "c3", "text": "b", "username": "can", "timestamp": z}]}),
            ("/m1/comments", {"data": [
                {"id": "c1", "text": "a", "username": "ali", "timestamp": z},
                {"id": "c2", "text": "a", "username": "ayse", "timestamp": z,
                 "replies": {"data": [{"username": "ben"}]}}],
                "paging": {"cursors": {"after": "X"}, "next": "https://x"}}),
            ("/9?", {"username": "ben"})])
        self.assertEqual([(y.id, y.yanitli) for y in s], [("c1", False), ("c2", True), ("c3", False)])
        self.assertEqual(s[0].etiket, "@ali")
        b = self.istekler[-2]
        self.assertEqual((b.get_method(), b.data), ("POST", b"comment_id=c1"))
        self.assertEqual((r.get_method(), r.data), ("POST", b"message=Merhaba+%26+ho%C5%9F"))

    def test_facebook(self):
        s, r = self.calistir(bot.Facebook("9", "GIZLI"), [
            ("/9/posts", {"data": [{"id": "p1"}]}),
            ("/p1/comments", {"data": [
                {"id": "c1", "message": "a", "created_time": "2027-01-01T10:00:00+0000"},
                {"id": "c2", "message": "a", "from": {"id": "9", "name": "Sayfa"},
                 "created_time": "2027-01-01T10:00:00+0000"}]}),
            ("/c1/likes", {"success": True}),
            ("/c1/comments", {"id": "r"})])
        self.assertEqual(self.istekler[-2].get_method(), "POST")
        self.assertEqual([y.kendi for y in s], [False, True])
        self.assertEqual([y.etiket for y in s], ["", "@[9]"])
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
        self.assertEqual(s[0].etiket, "@ali")
        self.assertEqual(json.loads(r.data)["snippet"]["parentId"], "c1")


if __name__ == "__main__":
    unittest.main()
