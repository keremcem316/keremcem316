import io
import os
import socket
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

import bot
import kurulum


class Temel(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.env = Path(d.name) / ".env"
        for m in (mock.patch.object(kurulum, "ENV", self.env), mock.patch.dict(os.environ, {}, clear=True),
                  mock.patch("sys.stdout", io.StringIO())):
            m.start()
            self.addCleanup(m.stop)


class Env(Temel):
    def test_digerlerini_korur(self):
        kurulum.env_yaz({"FB_PAGE_ID": "1"})
        kurulum.env_yaz({"YT_CHANNEL_ID": "UC"})
        kurulum.env_yaz({"FB_PAGE_ID": "2"})
        os.environ.clear()
        bot.env_yukle(self.env)
        self.assertEqual({a: d for a, d in os.environ.items() if d}, {"FB_PAGE_ID": "2", "YT_CHANNEL_ID": "UC"})


class Meta(Temel):
    SAYFA = {"name": "S", "id": "9", "access_token": "P",
             "instagram_business_account": {"id": "7", "username": "ben"}}

    def bagla(self, izinler=kurulum.IZINLER, sayfalar=(), portfoy=None):
        def istek(url, *, token=None, params=None, **k):
            if url.endswith("/oauth/access_token"):
                return {"access_token": "UZUN"}
            if url.endswith("/debug_token"):
                self.assertEqual(token, "1|s")
                return {"data": {"granular_scopes": [
                    {"scope": "pages_show_list", "target_ids": [portfoy["id"]] if portfoy else []},
                    {"scope": "instagram_basic", "target_ids": ["7"]}, {"scope": "public_profile"}]}}
            self.assertEqual(token, "UZUN")
            if url.endswith("/me/permissions"):
                return {"data": [{"permission": i, "status": "granted"} for i in izinler]}
            if url.endswith("/me/accounts"):
                return {"data": list(sayfalar)}
            self.assertTrue(url.endswith("/9"), url)
            return portfoy
        with mock.patch.object(bot, "istek", istek):
            return kurulum.meta_bagla("1", "s", "KISA")

    def test_tam(self):
        d, ad, ig, uyari = self.bagla(sayfalar=[self.SAYFA])
        self.assertEqual(d, {"FB_PAGE_ID": "9", "FB_PAGE_TOKEN": "P", "IG_USER_ID": "7", "IG_ACCESS_TOKEN": "P"})
        self.assertEqual((ad, ig, uyari), ("S", "ben", []))

    def test_portfoydeki_sayfa(self):
        self.assertEqual(self.bagla(portfoy=self.SAYFA)[1:3], ("S", "ben"))

    def test_instagram_eksikse_facebook_baglanir(self):
        bagsiz = {a: d for a, d in self.SAYFA.items() if a != "instagram_business_account"}
        for izinler, sayfa, metin in ((kurulum.IZINLER, bagsiz, "bağlı hesap yok"),
                                      (kurulum.FB_IZIN, self.SAYFA, "instagram_manage_comments")):
            d, _, ig, uyari = self.bagla(izinler, [sayfa])
            self.assertEqual((set(d), ig), ({"FB_PAGE_ID", "FB_PAGE_TOKEN"}, None))
            self.assertIn(metin, uyari[0])

    def test_begeni_izni_yoksa_uyarir(self):
        d, _, ig, uyari = self.bagla([*kurulum.FB_IZIN, *kurulum.IG_IZIN], [self.SAYFA])
        self.assertEqual((ig, len(d)), ("ben", 4))
        self.assertIn("beğenemez", uyari[0])

    def test_eksikler(self):
        with self.assertRaisesRegex(kurulum.Eksik, "pages_manage_engagement"):
            self.bagla(izinler=kurulum.FB_IZIN[:-1])
        with self.assertRaisesRegex(kurulum.Eksik, "Sayfası bulunamadı"):
            self.bagla()

    def test_sayfa_secimi(self):
        s = [{"name": n, "id": n, "access_token": n} for n in "AB"]
        with mock.patch("builtins.input", side_effect=["5", "x", "2"]):
            self.assertEqual(self.bagla(sayfalar=s)[1], "B")


class YouTube(Temel):
    def bagla(self, ek):
        """Tarayıcının yerine geçip gerçek yerel sunucuya döner."""
        def tarayici(adres):
            p = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(adres).query))

            def git():
                bos = socket.create_connection(("127.0.0.1", urllib.parse.urlparse(p["redirect_uri"]).port))
                self.addCleanup(bos.close)
                acici = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                for sorgu in ({"state": "sahte", "code": "KOTU"}, {"state": p["state"], **ek}):
                    try:
                        acici.open(p["redirect_uri"] + "/?" + urllib.parse.urlencode(sorgu), timeout=5).read()
                    except urllib.error.HTTPError as e:
                        e.close()
            t = threading.Thread(target=git)
            t.start()
            self.addCleanup(t.join)

        def istek(url, *, form=None, **k):
            if form:
                self.assertEqual(form["code"], "IYI")
                return {"access_token": "a", "refresh_token": "r"}
            return {"items": [{"id": "UC", "snippet": {"title": "Kanal"}}]}
        with mock.patch("webbrowser.open", tarayici), mock.patch.object(kurulum, "BAGLANTI_SURESI", 0.2), \
                mock.patch.object(bot, "istek", istek):
            return kurulum.youtube_bagla("i", "s")

    def test_tam(self):
        d, ad = self.bagla({"code": "IYI"})
        self.assertEqual((d["YT_CHANNEL_ID"], d["YT_REFRESH_TOKEN"], ad), ("UC", "r", "Kanal"))

    def test_reddedildi(self):
        with self.assertRaisesRegex(kurulum.Eksik, "access_denied"):
            self.bagla({"error": "access_denied"})


if __name__ == "__main__":
    unittest.main()
