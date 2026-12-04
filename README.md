# Tavan Masası v2

Mevcut panelden bağımsız, GitHub üzerinde ücretsiz çalışan ikinci sistem.
Hafta içi 18:40 (TSİ) Yahoo Finance günlük verisiyle tarar, `docs/data.json` üretir, `docs/index.html` bunu gösterir.

## Kurulum (yaklaşık 10 dakika)
1. GitHub'da yeni bir repo aç (Public; ücretsiz planda Pages için gerekir) ve bu klasörün içeriğini yükle.
2. `tickers.txt` içindeki kısa örnek listeyi tam hisse listesiyle değiştir. Mevcut panelin "2023–2026 (627 Hisse)" sekmesinden Excel indirip kodları yapıştırabilirsin.
3. Settings → Pages → Source: "Deploy from a branch", Branch: `main`, klasör `/docs`.
4. Actions sekmesinde workflow'u etkinleştir, "daily-scan" → "Run workflow" ile ilk taramayı elle çalıştır.
5. Site adresi: `https://KULLANICI.github.io/REPO/`
6. İsteğe bağlı Telegram: Settings → Secrets → Actions: `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`.

## Günlük kullanım
- Brüt takas / tek fiyat / VBTS tedbirli hisseleri `flags.txt` dosyasına yaz; öneriden çıkarılır.
- Sabah 09:55 teorik eşleşme fiyatını sayfadaki kutuya yaz; karar ve emir fiyatları hesaplanır.

## Bilmen gerekenler
- Yahoo verisi gecikmeli ve zaman zaman hatalı olabilir; tavan tespiti günlük veriyle yapılır (kapanış ≥ %9,5 ve gün yükseğinde). Açılış kilidi de günlük veriden tahmindir.
- Skor ve kurallar PDF'lerdeki tanıma göre kuruldu; eski panelle birebir aynı sonucu vermeyebilir. İlk haftalar iki sistemi yan yana karşılaştır.
- Public repoda site ve veri herkese açıktır.
- Yatırım tavsiyesi değildir.
