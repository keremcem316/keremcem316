# Yorum yanıtlama robotu

Instagram, Facebook Sayfası ve YouTube yorumlarını resmi API'lerle, `ayarlar.json`
içindeki kurallara göre yanıtlar. Python 3.11+ yeterlidir, ek paket gerekmez.

## Kullanım

```bash
python3 bot.py --dene "Fiyatı ne kadar?"   # hesap gerekmeden kuralları sına
cp .env.example .env                        # sonra hesap bilgilerini doldur
python3 bot.py                              # deneme: hiçbir şey paylaşmaz
python3 bot.py --gonder                     # yanıtları paylaşır
python3 bot.py --gonder --surekli 10        # her 10 dakikada bir
```

## Davranış

- `insana_birak` kelimelerini içeren yorumları (şikayet, iade vb.) beğenmez ve yanıtlamaz, size gösterir.
- Diğer yorumları önce beğenir, sonra yanıtlar. YouTube API'si yorum beğenmeye izin vermediği için orada yalnızca yanıt verir.
- Bir kuralın `yanitlar` listesinde her 15 dakikada bir sıradaki cevaba geçer (`cevap_degistirme_dakika`).
- 18:00-20:45 arasında yazılmış (Türkiye saati, `ek_cumle_saatleri`), 60 karakterden kısa yorumlara `ek_cumleler` listesinden bir cümle ekler (`ek_cumle_karakter`). Bir kuralda istemiyorsanız o kurala `"ek_cumle": false` yazın.
- Yanıtın sonuna uzun yorumlarda 👍, kısa yorumlarda 🌸 koyar (sınır: `uzun_yorum_karakter`). Hiçbir kurala uymayan ve ek cümle almayan yoruma yalnızca emoji yazar.
- Kendi yorumlarınızı, zaten yanıtladıklarınızı ve 24 saatten eski yorumları atlar.
- Her turda platform başına en fazla 20 yanıt verir.
- Son 25 gönderiye (YouTube'da son 100 yoruma) bakar.
- Kelimeler baştan eşleşir: `fiyat`, "fiyatı" yazımını da bulur. Tam kelime için sonuna `=` koyun: `sa=`.

## Gereken izinler

- **Instagram:** `pages_show_list`, `instagram_basic`, `instagram_manage_comments`, `instagram_manage_engagement`, `pages_read_engagement`
- **Facebook:** `pages_show_list`, `pages_read_engagement`, `pages_read_user_content`, `pages_manage_engagement`
- **YouTube:** YouTube Data API v3 ve `youtube.force-ssl` kapsamı

## Test

`python3 -m unittest`
