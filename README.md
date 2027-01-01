# Yorum yanıtlama robotu

Instagram, Facebook Sayfası ve YouTube yorumlarını resmi API'lerle beğenir ve yanıtlar.
Ek paket gerekmez, yalnızca Python 3.11 veya üstü yeterlidir.

## Nasıl davranır?

1. Yorumu beğenir (Instagram ve Facebook; YouTube API'si buna izin vermez).
2. Yorum sahibini etiketler (`@kullaniciadi`; Facebook'ta kapalıdır) ve yoruma uyan hazır cevabı yazar. Cevap her yorumda değişir, liste bitince başa döner.
3. 18:00-20:45 arasında yazılmış (Türkiye saati), 60 karakterden kısa yorumlara
   "Takipte kalın" gibi bir cümle ekler. İş birliği ve "yeni video ne zaman" cevaplarına eklemez.
4. Sonuna 40 karakterden kısa yorumlarda çiçek (🌸 🌷 🌹), daha uzunlarda el işareti (👍 👏 🙌) koyar.
   Emoji de her yorumda değişir.
   Hazır cevabı olmayan yoruma yalnızca emoji (ve uygunsa 3. maddedeki cümle) gider.

Şikayet, eleştiri ve "bot musun" gibi yorumları beğenmez, yanıtlamaz; size gösterir.
Kendi yorumlarınızı, zaten yanıtladıklarınızı ve 24 saatten eskileri atlar. Her turda
platform başına en fazla 20 yanıt verir. Son 25 gönderiye, YouTube'da son 100 yoruma bakar.
Özel mesajlara (DM) bakmaz.

## Kurulum (Windows)

### 1. Python
[python.org](https://www.python.org/downloads/) adresinden kurun.

### 2. Hesapları bağlama
Instagram hesabı İşletme veya İçerik Üretici türünde ve Facebook Sayfanıza bağlı olmalıdır.

`1-ayarla.bat` dosyasını açın ve menüden seçin:

- **1** Facebook ve Instagram'ı bağlar. Gereken sayfaları açar; sizden App ID, App secret ve
  Graph API Explorer anahtarını ister. Kimlikleri ve kalıcı anahtarı kendisi bulur.
- **2** YouTube'u bağlar. Sizden Client ID ve Client secret ister ("Desktop app" türünde).
- **3** Her hesaba bağlanıp neyin tamam, neyin eksik olduğunu söyler. Hiçbir şey paylaşmaz.

Facebook veya Instagram yorumları görünmüyorsa Meta uygulamanız geliştirme modunda olabilir; yayına alın.

### 3. Çalıştırma

| Dosya | Ne yapar? |
|---|---|
| `1-ayarla.bat` | Hesapları adım adım bağlar, eksikleri söyler |
| `2-dene.bat` | Ne yazacağını gösterir, hiçbir şey paylaşmaz |
| `3-yanitla.bat` | Yorumları bir kez gerçekten yanıtlar |
| `4-surekli.bat` | Her 10 dakikada bir yanıtlar; pencere açık kaldıkça çalışır |

Boş bıraktığınız platform atlanır. `.env` dosyasını kimseyle paylaşmayın.

## Ayarlar (`ayarlar.json`)

| Ayar | Anlamı |
|---|---|
| `insana_birak` | Bu kelimeler geçerse robot karışmaz |
| `kurallar` | Kelimeler ve hazır cevaplar |
| `ek_cumleler`, `ek_cumle_saatleri`, `ek_cumle_karakter` | "Takipte kalın" cümleleri, saatleri, uzunluk sınırı |
| `etiketle` | Yorum sahibi hangi platformda etiketlensin. Facebook için Meta uygulamanızda **Page Mentioning** özelliği gerekir |
| `uzun_yorum_karakter`, `uzun_emojiler`, `kisa_emojiler` | Emoji sınırı ve emojiler |
| `azami_yas_saat`, `tur_basina_azami`, `yanit_arasi_saniye` | Yaş sınırı, tur başına yanıt, yanıtlar arası bekleme |

Kelimeler baştan eşleşir: `fiyat`, "fiyatı" yazımını da bulur. Tam kelime için sonuna `=` koyun: `sa=`.

Mac/Linux'ta: `python3 kurulum.py`, sonra `python3 bot.py` (`--gonder`, `--surekli 10`).
Tek bir yorumu sınamak için: `py bot.py --dene "Harika"`. Testler: `py -m unittest`.
