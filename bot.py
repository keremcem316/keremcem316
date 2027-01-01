"""Instagram, Facebook Sayfası ve YouTube yorumlarını resmi API'lerle beğenir ve yanıtlar.

Varsayılan mod denemedir: hiçbir şey paylaşmaz, ne yazacağını gösterir.
Gerçekten yanıtlamak için: python3 bot.py --gonder
"""
import argparse
import http.client
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
AZAMI_DENEME = 3


@dataclass
class Yorum:
    id: str
    metin: str
    yazar: str
    tarih: datetime
    kendi: bool = False
    yanitli: bool = False
    etiket: str = ""


def istek(url, *, token=None, params=None, form=None, govde=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    basliklar, veri = {}, None
    if token:  # Adrese değil başlığa konur ki kayıtlara sızmasın.
        basliklar["Authorization"] = f"Bearer {token}"
    if form is not None:
        veri = urllib.parse.urlencode(form).encode()
    elif govde is not None:
        veri = json.dumps(govde).encode()
        basliklar["Content-Type"] = "application/json"
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, data=veri, headers=basliklar), timeout=30
        ) as yanit:
            return json.load(yanit)
    except http.client.HTTPException as e:  # Yarım kalan yanıt, sürekli modu durdurmasın.
        raise OSError(f"bağlantı koptu: {e!r}") from e


def tarih_oku(metin):
    return datetime.fromisoformat(re.sub(r"([+-]\d\d)(\d\d)$", r"\1:\2", metin.replace("Z", "+00:00")))


class Meta:
    def __init__(self, hesap, token):
        self.hesap, self.token = hesap, token
        self.kok = f"https://graph.facebook.com/{os.environ.get('GRAPH_VERSION') or 'v24.0'}"

    def al(self, yol, **params):
        return istek(f"{self.kok}/{yol}", token=self.token, params=params)

    def hepsi(self, yol, azami_sayfa=10, **params):
        for _ in range(azami_sayfa):
            sayfa = self.al(yol, **params)
            yield from sayfa.get("data", [])
            sayfalama = sayfa.get("paging", {})
            sonraki = sayfalama.get("cursors", {}).get("after")
            if not sayfalama.get("next") or not sonraki:
                return
            params["after"] = sonraki


class Instagram(Meta):
    ad = "instagram"

    def yorumlar(self):
        ben = self.al(self.hesap, fields="username")["username"]
        for gonderi in self.al(f"{self.hesap}/media", fields="id", limit=25).get("data", []):
            for y in self.hepsi(f"{gonderi['id']}/comments", limit=50,
                                fields="id,text,username,timestamp,replies{username}"):
                yanitlar = y.get("replies", {}).get("data", [])
                yield Yorum(y["id"], y.get("text", ""), y.get("username", "?"),
                            tarih_oku(y["timestamp"]), y.get("username") == ben,
                            any(r.get("username") == ben for r in yanitlar),
                            f"@{y['username']}" if y.get("username") else "")

    def begen(self, yorum_id):
        istek(f"{self.kok}/{self.hesap}/likes", token=self.token, form={"comment_id": yorum_id})

    def yanitla(self, yorum_id, metin):
        istek(f"{self.kok}/{yorum_id}/replies", token=self.token, form={"message": metin})


class Facebook(Meta):
    ad = "facebook"

    def yorumlar(self):
        for gonderi in self.al(f"{self.hesap}/posts", fields="id", limit=25).get("data", []):
            for y in self.hepsi(f"{gonderi['id']}/comments", limit=50, filter="toplevel",
                                order="reverse_chronological",
                                fields="id,message,from,created_time,comments{from}"):
                yazar = y.get("from", {})
                yanitlar = y.get("comments", {}).get("data", [])
                yield Yorum(y["id"], y.get("message", ""), yazar.get("name", "?"),
                            tarih_oku(y["created_time"]), yazar.get("id") == self.hesap,
                            any(r.get("from", {}).get("id") == self.hesap for r in yanitlar),
                            f"@[{yazar['id']}]" if yazar.get("id") else "")

    def begen(self, yorum_id):
        istek(f"{self.kok}/{yorum_id}/likes", token=self.token, form={})

    def yanitla(self, yorum_id, metin):
        istek(f"{self.kok}/{yorum_id}/comments", token=self.token, form={"message": metin})


class YouTube:
    ad = "youtube"
    kok = "https://www.googleapis.com/youtube/v3"
    begen = None  # YouTube API'sinde yorum beğenme yok.

    def __init__(self, kanal, istemci, sifre, yenileme):
        self.kanal = kanal
        self.kimlik = {"client_id": istemci, "client_secret": sifre,
                       "refresh_token": yenileme, "grant_type": "refresh_token"}
        self.token = None

    def yorumlar(self):
        self.token = istek("https://oauth2.googleapis.com/token", form=self.kimlik)["access_token"]
        sayfa = istek(f"{self.kok}/commentThreads", token=self.token, params={
            "part": "snippet,replies", "allThreadsRelatedToChannelId": self.kanal,
            "order": "time", "maxResults": 100, "textFormat": "plainText"})
        for t in sayfa.get("items", []):
            ust = t["snippet"]["topLevelComment"]
            s = ust["snippet"]
            yanitlar = t.get("replies", {}).get("comments", [])
            ad = s.get("authorDisplayName", "?")
            yield Yorum(ust["id"], s.get("textDisplay", ""), ad,
                        tarih_oku(s["publishedAt"]), self.benim(s),
                        any(self.benim(r["snippet"]) for r in yanitlar),
                        ad if ad.startswith("@") else "")

    def benim(self, s):
        return s.get("authorChannelId", {}).get("value") == self.kanal

    def yanitla(self, yorum_id, metin):
        istek(f"{self.kok}/comments?part=snippet", token=self.token,
              govde={"snippet": {"parentId": yorum_id, "textOriginal": metin}})


def sade(metin):
    """Küçük harfe çevirir, Türkçe harfleri sadeleştirir: 'FİYATI' -> 'fiyati'."""
    metin = unicodedata.normalize("NFKD", metin.replace("ı", "i").replace("İ", "i").lower())
    return "".join(c for c in metin if not unicodedata.combining(c))


def gecer(kelime, metin):
    """Kelime başından eşler; 'fiyat' -> 'fiyatı' bulunur. Sonda '=' varsa tam kelime arar."""
    tam = kelime.endswith("=")
    kalip = r"\b" + re.escape(sade(kelime.rstrip("=")))
    return re.search(kalip + (r"\b" if tam else ""), sade(metin)) is not None


def ek_saatinde(tarih, ayar):
    """Yorumun yazıldığı saat ek cümle aralığında mı? İki uç da dahildir."""
    yerel = tarih.astimezone(timezone(timedelta(hours=ayar["utc_farki_saat"])))
    bas, son = ayar["ek_cumle_saatleri"]
    return bas <= yerel.strftime("%H:%M") <= son


class Sira:
    """Her listede sıradaki cevabı verir; liste bitince başa döner."""

    def __init__(self, db=None):
        self.n = dict(db.execute("SELECT liste, n FROM sira")) if db else {}

    def sec(self, liste):
        i = self.n.get(liste[0], 0)
        self.n[liste[0]] = i + 1
        return liste[i % len(liste)]

    def sakla(self, db):
        db.executemany("INSERT OR REPLACE INTO sira VALUES (?,?)", self.n.items())


def karar(yorum, ayar, sira):
    """Yanıt metnini döner; yorum size bırakılacaksa None."""
    if any(gecer(k, yorum.metin) for k in ayar["insana_birak"]):
        return None
    uzunluk = len(yorum.metin.strip())
    parcalar, ek_olur = [], True
    for kural in ayar["kurallar"]:
        if any(gecer(k, yorum.metin) for k in kural["kelimeler"]):
            parcalar.append(sira.sec(kural["yanitlar"]))
            ek_olur = kural.get("ek_cumle", True)
            break
    if ek_olur and uzunluk < ayar["ek_cumle_karakter"] and ek_saatinde(yorum.tarih, ayar):
        if parcalar and parcalar[0][-1] not in ".!?":
            parcalar[0] += "."
        parcalar.append(sira.sec(ayar["ek_cumleler"]))
    parcalar.append(sira.sec(
        ayar["uzun_emojiler"] if uzunluk >= ayar["uzun_yorum_karakter"] else ayar["kisa_emojiler"]))
    if yorum.etiket:
        parcalar.insert(0, yorum.etiket)
    return " ".join(parcalar)


def db_ac(yol):
    db = sqlite3.connect(yol)
    db.execute("""CREATE TABLE IF NOT EXISTS yorum (platform TEXT, id TEXT, durum TEXT,
        deneme INTEGER DEFAULT 0, yazar TEXT, metin TEXT, yanit TEXT, zaman TEXT,
        PRIMARY KEY (platform, id))""")
    db.execute("CREATE TABLE IF NOT EXISTS sira (liste TEXT PRIMARY KEY, n INTEGER)")
    return db


def kaydet(db, platform, y, durum, deneme, yanit=None):
    db.execute("INSERT OR REPLACE INTO yorum VALUES (?,?,?,?,?,?,?,?)",
               (platform, y.id, durum, deneme, y.yazar, y.metin, yanit,
                datetime.now(timezone.utc).isoformat()))
    db.commit()


def tur(platform, ayar, db, gonder, bekle=time.sleep):
    """Bir platformdaki yeni yorumları işler, gönderilen (denemede: gösterilen) sayısını döner."""
    sinir = datetime.now(timezone.utc) - timedelta(hours=ayar["azami_yas_saat"])
    sayi = 0
    sira = Sira(db)
    for y in platform.yorumlar():
        if y.kendi or y.yanitli or y.tarih < sinir:
            continue
        eski = db.execute("SELECT durum, deneme FROM yorum WHERE platform=? AND id=?",
                          (platform.ad, y.id)).fetchone()
        if eski and not (eski[0] == "hata" and eski[1] < AZAMI_DENEME):
            continue
        if not ayar["etiketle"][platform.ad]:
            y.etiket = ""
        metin = karar(y, ayar, sira)
        if metin is None:
            print(f"[{platform.ad}] SİZE BIRAKILDI  {y.yazar}: {y.metin!r}")
            if gonder:
                kaydet(db, platform.ad, y, "insan", 0)
            continue
        if sayi >= ayar["tur_basina_azami"]:
            break
        print(f"[{platform.ad}] {'YANIT' if gonder else 'DENEME'}{' + BEĞENİ' if platform.begen else ''}  {y.yazar}: {y.metin!r} -> {metin!r}")
        sayi += 1
        if not gonder:
            continue
        deneme = (eski[1] if eski else 0) + 1
        # Önce kaydedilir: yarıda kesilirse aynı kişiye iki kez yazılmaz.
        sira.sakla(db)
        kaydet(db, platform.ad, y, "gonderiliyor", deneme, metin)
        if platform.begen:
            try:
                platform.begen(y.id)
            except (OSError, ValueError) as e:  # Beğeni olmasa da yanıt verilir.
                ayrinti = hata_metni(e) if isinstance(e, urllib.error.HTTPError) else e
                print(f"[{platform.ad}] beğenilemedi: {ayrinti}", file=sys.stderr)
        try:
            platform.yanitla(y.id, metin)
        except urllib.error.HTTPError as e:
            # Sunucu hatasında yanıt yayımlanmış olabilir; yalnızca kesin retlerde yeniden denenir.
            kaydet(db, platform.ad, y, "hata" if e.code < 500 else "belirsiz", deneme, metin)
            print(f"[{platform.ad}] gönderilemedi: {hata_metni(e)}", file=sys.stderr)
        except (OSError, ValueError) as e:
            kaydet(db, platform.ad, y, "belirsiz", deneme, metin)
            print(f"[{platform.ad}] sonuç belirsiz, elle bakın: {e}", file=sys.stderr)
        else:
            kaydet(db, platform.ad, y, "gonderildi", deneme, metin)
        bekle(ayar["yanit_arasi_saniye"])
    return sayi


def hata_metni(e):
    return f"HTTP {e.code} {e.read().decode(errors='replace')[:300]}"


def env_yukle(yol):
    if yol.exists():
        for satir in yol.read_text(encoding="utf-8-sig").splitlines():
            if "=" in satir and not satir.lstrip().startswith("#"):
                ad, deger = satir.split("=", 1)
                os.environ.setdefault(ad.strip(), deger.strip())


def platformlar():
    tanim = [
        (Instagram, ["IG_USER_ID", "IG_ACCESS_TOKEN"]),
        (Facebook, ["FB_PAGE_ID", "FB_PAGE_TOKEN"]),
        (YouTube, ["YT_CHANNEL_ID", "YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"]),
    ]
    for sinif, adlar in tanim:
        degerler = [os.environ.get(a, "") for a in adlar]
        if all(degerler):
            yield sinif(*degerler)
        elif any(degerler):
            eksik = [a for a, d in zip(adlar, degerler) if not d]
            print(f"{sinif.ad} atlandı, eksik: {', '.join(eksik)}", file=sys.stderr)


def main():
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(errors="replace")  # Emoji gösteremeyen pencerede durmasın.
    p = argparse.ArgumentParser(description="Sosyal medya yorum yanıtlayıcı")
    p.add_argument("--gonder", action="store_true", help="yanıtları gerçekten paylaş")
    p.add_argument("--surekli", type=int, metavar="DAKIKA", help="bu aralıkla tekrarla")
    p.add_argument("--dene", metavar="YORUM", help="hesap gerekmeden bir yorumu kurallarda sına")
    a = p.parse_args()
    if a.surekli is not None and a.surekli < 1:
        p.error("--surekli en az 1 olmalı")
    ayar = json.loads((KLASOR / "ayarlar.json").read_text(encoding="utf-8-sig"))
    if a.dene:
        print(karar(Yorum("1", a.dene, "", datetime.now(timezone.utc), etiket="@deneme"), ayar, Sira()) or "Size bırakılır")
        return 0
    env_yukle(KLASOR / ".env")
    liste = list(platformlar())
    if not liste:
        print("Henüz bağlı hesap yok. Önce 1-ayarla.bat (veya kurulum.py) ile hesapları bağlayın.", file=sys.stderr)
        return 1
    db = db_ac(KLASOR / "yorumlar.db")
    while True:
        hatali = False
        for platform in liste:
            try:
                print(f"[{platform.ad}] {tur(platform, ayar, db, a.gonder)} yanıt")
            except urllib.error.HTTPError as e:
                hatali = True
                print(f"[{platform.ad}] okunamadı: {hata_metni(e)}", file=sys.stderr)
            except (OSError, ValueError, KeyError) as e:
                hatali = True
                print(f"[{platform.ad}] okunamadı: {e!r}", file=sys.stderr)
        if not a.surekli:
            return int(hatali)
        time.sleep(a.surekli * 60)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
