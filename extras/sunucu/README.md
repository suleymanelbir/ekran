# Sunucu tarafı yardımcılar (SFTP hedefi için)

ekran videoları SFTP ile bir Linux sunucuya gönderiyorsa, bu iki küçük betik sunucuda çalışır.
Root gerekmez, n8n ya da Docker gerekmez; yalnız `bash`, `curl`, `jq` ve cron.

| Betik | Ne yapar |
|---|---|
| `ekran-telegram.sh` | Klasöre düşen yeni `.mp4` / `.gif` / `.png` dosyasını Telegram'a gönderir (dakikada bir). 50 MB üstünde dosya yerine sunucudaki yolunu yazar. Aynı dosyayı iki kez göndermez. |
| `ekran-temizlik.sh` | 30 günden eski dosyaları siler (`EKRAN_KEEP_DAYS`). Alt klasörlere dokunmaz: saklanacakları `arsiv/` altına taşı. `--dene` yalnız listeler. |

## Kurulum

```bash
mkdir -p ~/bin ~/.local/state
cp ekran-telegram.sh ekran-temizlik.sh ~/bin/ && chmod +x ~/bin/ekran-*.sh
( crontab -l; \
  echo '20 3 * * * $HOME/bin/ekran-temizlik.sh >> $HOME/.local/state/ekran-temizlik.log 2>&1'; \
  echo '* * * * * $HOME/bin/ekran-telegram.sh >> $HOME/.local/state/ekran-telegram.log 2>&1' ) | crontab -
```

## Telegram botu

1. Telegram'da **@BotFather** → `/newbot` → bir ad ver. Verdiği belirteci (token) sakla.
2. Sunucuda ayar dosyası (belirteç yalnız bu dosyada durur):
   ```bash
   mkdir -p ~/.config && nano ~/.config/ekran-telegram.env && chmod 600 ~/.config/ekran-telegram.env
   ```
   İçine:
   ```
   TELEGRAM_BOT_TOKEN=buraya-belirteç
   TELEGRAM_CHAT_ID=
   ```
3. Telegram'da yeni bota bir mesaj yaz (gruba göndermek istersen botu gruba ekleyip grupta yaz), sonra:
   ```bash
   ~/bin/ekran-telegram.sh --chat-id
   ```
   Çıkan numarayı `TELEGRAM_CHAT_ID=` satırına yaz. Bir dakika içinde klasördeki videolar gelmeye başlar.

Günlükler: `~/.local/state/ekran-telegram.log`, `~/.local/state/ekran-temizlik.log`
