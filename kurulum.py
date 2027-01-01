"""Hesapları adım adım bağlayan kurulum sihirbazı. Bilgiler yalnızca bu bilgisayardaki .env dosyasına yazılır."""
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import bot

ENV = bot.KLASOR / ".env"
FB_IZIN = ["pages_show_list", "pages_read_engagement", "pages_read_user_content", "pages_manage_engagement"]
IG_IZIN = ["instagram_basic", "instagram_manage_comments"]
IG_BEGENI = "instagram_manage_engagement"
ISLETME = "business_management"  # Yalnızca işletme portföyündeki Sayfalar için.
IZINLER = [*FB_IZIN, *IG_IZIN, IG_BEGENI, ISLETME]
SAYFA_ALANLARI = "name,id,access_token,instagram_business_account{id,username}"
BAGLANTI_SURESI = 3
YT_IZIN = "https://www.googleapis.com/auth/youtube.force-ssl"


class Eksik(Exception):
    """Kullanıcıya gösterilecek, ne yapması gerektiğini anlatan hata."""


def sor(soru):
    while True:
        yanit = input(f"{soru}: ").strip().strip('"').strip()
        if yanit:
            return yanit
        print("  Boş bırakılamaz. Vazgeçmek için Ctrl+C.")


def bekle(metin):
    input(f"{metin}\n  Bitince Enter'a basın... ")


def ac(adres):
    print(f"  Tarayıcıda açılıyor: {adres}")
    webbrowser.open(adres)


def env_yaz(yeni):
    kaynak = ENV if ENV.exists() else bot.KLASOR / ".env.example"
    satirlar, kalan = [], dict(yeni)
    for satir in kaynak.read_text(encoding="utf-8-sig").splitlines():
        ad = satir.split("=", 1)[0].strip()
        satirlar.append(f"{ad}={kalan.pop(ad)}" if ad in kalan else satir)
    satirlar += [f"{ad}={deger}" for ad, deger in kalan.items()]
    ENV.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    ENV.chmod(0o600)
    os.environ.update(yeni)


def sec(baslik, liste, ad):
    if len(liste) == 1:
        return liste[0]
    print(baslik)
    for i, x in enumerate(liste, 1):
        print(f"  {i}. {ad(x)}")
    while True:
        no = sor("Numarası")
        if no.isdigit() and 1 <= int(no) <= len(liste):
            return liste[int(no) - 1]


def onaylanan_sayfalar(meta, uygulama, sifre):
    """İşletme portföyündeki Sayfalar listede çıkmayabilir; onay penceresinde seçilenleri tek tek okur."""
    bilgi = bot.istek(f"{meta.kok}/debug_token", token=f"{uygulama}|{sifre}",
                      params={"input_token": meta.token})["data"]
    kimlikler = {k for g in bilgi.get("granular_scopes", [])
                 if g["scope"] in FB_IZIN for k in g.get("target_ids", [])}
    sayfalar = []
    for k in sorted(kimlikler):
        try:
            sayfalar.append(meta.al(k, fields=SAYFA_ALANLARI))
        except urllib.error.HTTPError as e:
            print(f"  {k} numaralı Sayfa okunamadı: {bot.hata_metni(e)}")
    return [s for s in sayfalar if "access_token" in s]


def meta_bagla(uygulama, sifre, anahtar):
    """Kısa ömürlü anahtardan kalıcı Sayfa anahtarını ve kimlikleri bulur.

    (ayarlar, Sayfa adı, Instagram adı, uyarılar) döner. Instagram eksikse yalnızca Facebook bağlanır.
    """
    meta = bot.Meta("me", anahtar)
    meta.token = bot.istek(f"{meta.kok}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": uygulama,
        "client_secret": sifre, "fb_exchange_token": anahtar})["access_token"]
    verilen = {i["permission"] for i in meta.al("me/permissions")["data"] if i["status"] == "granted"}
    eksik = [i for i in FB_IZIN if i not in verilen]
    if eksik:
        raise Eksik("Anahtarda şu izinler yok:\n    " + "\n    ".join(eksik)
                    + "\n  Graph API Explorer'da bunları ekleyip anahtarı yeniden oluşturun.")
    sayfalar = (list(meta.hepsi("me/accounts", limit=100, fields=SAYFA_ALANLARI))
                or onaylanan_sayfalar(meta, uygulama, sifre))
    if not sayfalar:
        raise Eksik("Hiç Facebook Sayfası bulunamadı.\n"
                    "  - Anahtarı oluştururken açılan pencerede Sayfanızı işaretleyin.\n"
                    "  - Sayfada yönetici olduğunuzdan emin olun.\n"
                    "  - Sayfa bir işletme portföyündeyse 'business_management' iznini de ekleyin.")
    sayfa = sec("Hangi Sayfa?", sayfalar, lambda s: s["name"])
    degerler = {"FB_PAGE_ID": sayfa["id"], "FB_PAGE_TOKEN": sayfa["access_token"]}
    ig, uyarilar = sayfa.get("instagram_business_account"), []
    ig_eksik = [i for i in IG_IZIN if i not in verilen]
    if ig_eksik:
        uyarilar.append("EKSİK  Instagram: anahtarda şu izinler yok: " + ", ".join(ig_eksik)
                        + "\n         İzinleri ekleyip bu adımı tekrarlayın.")
        return degerler, sayfa["name"], None, uyarilar
    if not ig:
        uyarilar.append("EKSİK  Instagram: bu Sayfaya bağlı hesap yok.\n"
                        "         Instagram > Profili düzenle > Sayfa kısmından bağlayıp bu adımı tekrarlayın.")
        return degerler, sayfa["name"], None, uyarilar
    if IG_BEGENI not in verilen:
        uyarilar.append(f"NOT    Instagram: {IG_BEGENI} izni yok; robot yanıtlar ama beğenemez.")
    degerler |= {"IG_USER_ID": ig["id"], "IG_ACCESS_TOKEN": sayfa["access_token"]}
    return degerler, sayfa["name"], ig.get("username", ig["id"]), uyarilar


def meta_kur():
    print("\n--- FACEBOOK VE INSTAGRAM ---")
    print("\nAdım 1/3: Meta uygulaması")
    ac("https://developers.facebook.com/apps")
    print("  a) Create App deyin. Ad ve e-posta yazıp Next deyin.")
    print("  b) Şu iki kullanım alanını işaretleyin (biri soluksa diğeriyle devam edin):")
    print("       Manage everything on your Page")
    print("       Manage messaging and content on Instagram")
    print("  c) Business sorusunda 'I don't want to connect a business portfolio yet' seçilebilir.")
    print("  d) Go to dashboard deyin, Use cases > Customize kısmında şu izinlere Add deyin:")
    print("     Facebook:  " + "\n                ".join(FB_IZIN))
    print("     Instagram: " + "\n                ".join([*IG_IZIN, IG_BEGENI]))
    print("     Instagram'da 'API setup with Facebook login' seçeneğini kullanın.")
    print("  Instagram izinlerini bulamazsanız geçin; önce yalnızca Facebook bağlanır.")
    bekle("  (Uygulamanız hazırsa bu adımı geçin.)")
    print("\nAdım 2/3: Uygulama bilgileri (App settings > Basic)")
    uygulama = sor("App ID")
    sifre = sor("App secret (Show'a basınca görünür)")
    print("\nAdım 3/3: Anahtar")
    ac("https://developers.facebook.com/tools/explorer")
    print("  a) Meta App kutusunda kendi uygulamanızı seçin.")
    print("  b) Permissions kısmına yukarıdaki izinleri ekleyin.")
    print(f"     Sayfanız bir işletme portföyündeyse {ISLETME} iznini de ekleyin.")
    print("  c) Generate Access Token deyin, Sayfanızı ve Instagram hesabınızı işaretleyin.")
    degerler, sayfa, ig, uyarilar = meta_bagla(uygulama, sifre, sor("Access Token kutusundaki yazıyı yapıştırın"))
    env_yaz(degerler)
    print(f"\n  TAMAM  Facebook: {sayfa}")
    if ig:
        print(f"  TAMAM  Instagram: {ig}")
    for u in uyarilar:
        print(f"  {u}")


def kod_bekle(sunucu, durum, sure=300):
    """Google'ın tarayıcı üzerinden bu bilgisayara geri gönderdiği kodu alır."""
    sonuc = {}

    class Alici(BaseHTTPRequestHandler):
        timeout = BAGLANTI_SURESI  # Tarayıcının açtığı boş bağlantıda takılmasın.

        def do_GET(self):
            p = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            gecerli = p.get("state") == durum and ("code" in p or "error" in p)
            if gecerli:
                sonuc.update(p)
            self.send_response(200 if gecerli else 404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            if gecerli:
                self.wfile.write("Bu sekmeyi kapatip kurulum penceresine donebilirsiniz.".encode())

        def log_message(self, *a):
            pass

    sunucu.RequestHandlerClass = Alici
    son = time.monotonic() + sure
    while not sonuc:
        sunucu.timeout = son - time.monotonic()
        if sunucu.timeout <= 0:
            raise Eksik("Google onayı 5 dakika içinde gelmedi. Yeniden deneyin.")
        sunucu.handle_request()
    if "error" in sonuc:
        raise Eksik(f"Google izin vermedi: {sonuc['error']}\n"
                    "  Audience sayfasında uygulamayı yayımladığınızdan (Publish app) emin olun.")
    return sonuc["code"]


def youtube_bagla(istemci, sifre):
    durum = secrets.token_urlsafe(24)
    with HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler) as sunucu:
        donus = f"http://127.0.0.1:{sunucu.server_port}"
        ac("https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
            "client_id": istemci, "redirect_uri": donus, "response_type": "code",
            "scope": YT_IZIN, "access_type": "offline", "prompt": "consent", "state": durum}))
        kod = kod_bekle(sunucu, durum)
    yanit = bot.istek("https://oauth2.googleapis.com/token", form={
        "client_id": istemci, "client_secret": sifre, "code": kod,
        "grant_type": "authorization_code", "redirect_uri": donus})
    kanallar = bot.istek(f"{bot.YouTube.kok}/channels", token=yanit["access_token"],
                         params={"part": "snippet", "mine": "true"}).get("items", [])
    if not kanallar:
        raise Eksik("Seçtiğiniz Google hesabında YouTube kanalı yok. Yeniden deneyip doğru hesabı seçin.")
    return {"YT_CHANNEL_ID": kanallar[0]["id"], "YT_CLIENT_ID": istemci, "YT_CLIENT_SECRET": sifre,
            "YT_REFRESH_TOKEN": yanit["refresh_token"]}, kanallar[0]["snippet"]["title"]


def youtube_kur():
    print("\n--- YOUTUBE ---")
    print("\nAdım 1/4: Üstteki proje listesinden yeni bir proje açın ve Enable'a basın.")
    ac("https://console.cloud.google.com/apis/library/youtube.googleapis.com")
    bekle("")
    print("\nAdım 2/4: Uygulama adını ve e-postanızı yazın, External seçin.")
    print("  Sonra Audience sayfasında Publish app deyin; yoksa bağlantı 7 günde bir kopar.")
    ac("https://console.cloud.google.com/auth/overview")
    bekle("")
    print("\nAdım 3/4: Create client deyin, tür olarak 'Desktop app' seçin.")
    ac("https://console.cloud.google.com/auth/clients")
    istemci = sor("Client ID")
    sifre = sor("Client secret")
    print("\nAdım 4/4: Açılan sayfada kanalınızın hesabını seçip izin verin.")
    print("  'Doğrulanmamış uygulama' uyarısında: Advanced (Gelişmiş) > devam et. Uygulama sizindir.")
    degerler, kanal = youtube_bagla(istemci, sifre)
    env_yaz(degerler)
    print(f"\n  TAMAM  YouTube: {kanal}")


def kontrol():
    """Her platforma gerçekten bağlanıp yorumları okur; hiçbir şey paylaşmaz."""
    print("\n--- KONTROL (hiçbir şey paylaşılmaz) ---")
    bagli = {p.ad: p for p in bot.platformlar()}
    for ad in ("facebook", "instagram", "youtube"):
        if ad not in bagli:
            print(f"  EKSİK  {ad}: henüz bağlanmadı")
            continue
        try:
            print(f"  TAMAM  {ad}: {len(list(bagli[ad].yorumlar()))} yorum okunabildi")
        except urllib.error.HTTPError as e:
            print(f"  HATA   {ad}: {bot.hata_metni(e)}")
        except (OSError, ValueError, KeyError) as e:
            print(f"  HATA   {ad}: {e!r}")


def main():
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(errors="replace")
    bot.env_yukle(ENV)
    print("YORUM ROBOTU KURULUMU\nBilgiler yalnızca bu bilgisayardaki .env dosyasına yazılır, kimseyle paylaşmayın.")
    while True:
        print("\n1. Facebook ve Instagram'ı bağla\n2. YouTube'u bağla\n3. Eksikleri kontrol et\n0. Çıkış")
        secim = input("Seçiminiz: ").strip()
        if secim == "0":
            return
        islem = {"1": meta_kur, "2": youtube_kur, "3": kontrol}.get(secim)
        if not islem:
            continue
        try:
            islem()
        except Eksik as e:
            print(f"\n  EKSİK  {e}")
        except urllib.error.HTTPError as e:
            print(f"\n  HATA   Bilgiler kabul edilmedi: {bot.hata_metni(e)}\n"
                  "  Eksik veya yanlış kopyalanmış olabilir; anahtar eskidiyse yenisini oluşturun.")
        except (OSError, ValueError, KeyError) as e:
            print(f"\n  HATA   {e!r}")
        except KeyboardInterrupt:
            print("\n  Vazgeçildi, menüye dönülüyor.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print()
