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

### 2. Facebook ve Instagram
Instagram hesabı İşletme veya İçerik Üretici türünde ve Facebook Sayfanıza bağlı olmalıdır.

1. [developers.facebook.com](https://developers.facebook.com) → **My Apps → Create App** →
   **Manage everything on your Page**.
2. **Customize** bölümünde şu izinleri ekleyin: `pages_show_list`, `pages_read_engagement`,
   `pages_read_user_content`, `pages_manage_engagement`, `instagram_basic`,
   `instagram_manage_comments`, `instagram_manage_engagement`.
3. [Graph API Explorer](https://developers.facebook.com/tools/explorer)'da uygulamanızı seçin, aynı
   izinleri ekleyin, **Generate Access Token** deyin, Sayfanızı ve Instagram hesabınızı onaylayın.
4. Anahtarı [Access Token Debugger](https://developers.facebook.com/tools/debug/accesstoken)'a
   yapıştırıp **Extend Access Token** ile uzatın.
5. Uzatılmış anahtarı Explorer'a yapıştırıp şu sorguyu gönderin:
   `me/accounts?fields=name,id,access_token,instagram_business_account`
6. `1-ayarla.bat` dosyasını açın ve doldurun:
   - `FB_PAGE_ID`: Sayfanın `id` değeri
   - `FB_PAGE_TOKEN` **ve** `IG_ACCESS_TOKEN`: `access_token` (ikisine de aynısı)
   - `IG_USER_ID`: `instagram_business_account` içindeki `id`

### 3. YouTube
1. [console.cloud.google.com](https://console.cloud.google.com)'da proje açın, **YouTube Data API v3**'ü etkinleştirin.
2. **Google Auth Platform**'da uygulama bilgilerini girin, **External** seçin. **Audience** sayfasında
   **Publish app** deyin; "Testing" durumunda anahtar 7 günde geçersiz olur.
3. **Clients → Create client → Web application**. Authorized redirect URI:
   `https://developers.google.com/oauthplayground`
4. Verilen bilgileri `YT_CLIENT_ID` ve `YT_CLIENT_SECRET` satırlarına yazın.
5. [OAuth Playground](https://developers.google.com/oauthplayground)'da dişliden **Use your own OAuth
   credentials**'ı işaretleyip aynı bilgileri girin. Soldaki kutuya
   `https://www.googleapis.com/auth/youtube.force-ssl` yazıp **Authorize APIs** deyin, kanalınızı seçin.
6. **Exchange authorization code for tokens** deyin, **Refresh token**'ı `YT_REFRESH_TOKEN` satırına yazın.
7. [youtube.com/account_advanced](https://www.youtube.com/account_advanced) sayfasındaki `UC...` kimliğini
   `YT_CHANNEL_ID` satırına yazın.

### 4. Çalıştırma

| Dosya | Ne yapar? |
|---|---|
| `1-ayarla.bat` | Hesap bilgilerini yazacağınız `.env` dosyasını açar |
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

Mac/Linux'ta: `cp .env.example .env`, sonra `python3 bot.py` (`--gonder`, `--surekli 10`).
Tek bir yorumu sınamak için: `py bot.py --dene "Harika"`. Testler: `py -m unittest`.
