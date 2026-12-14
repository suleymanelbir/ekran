#!/usr/bin/env bash
# ekran'ın SFTP ile yüklediği yeni videoları / GIF'leri / görüntüleri Telegram'a gönderir.
# cron ile dakikada bir çalışır; gönderilenleri hatırlar, aynı dosyayı iki kez göndermez.
#
# Kurulum: extras/sunucu/README.md
#   ~/.config/ekran-telegram.env (chmod 600):
#     TELEGRAM_BOT_TOKEN=123456:ABC...
#     TELEGRAM_CHAT_ID=123456789
#   Sohbet numarasını bulmak için: bota bir mesaj yaz, sonra  ekran-telegram.sh --chat-id
set -u
DIR="${EKRAN_DIR:-$HOME/ekran-videolar}"
ENV_FILE="${EKRAN_TELEGRAM_ENV:-$HOME/.config/ekran-telegram.env}"
STATE="$HOME/.local/state/ekran-telegram.sent"
LIMIT=$((49 * 1024 * 1024))   # Telegram botları en fazla 50 MB dosya yükleyebilir

[ -f "$ENV_FILE" ] || { [ "${1:-}" = "--chat-id" ] && echo "Önce $ENV_FILE dosyasına TELEGRAM_BOT_TOKEN yaz." >&2; exit 0; }
# shellcheck disable=SC1090
. "$ENV_FILE"
[ -n "${TELEGRAM_BOT_TOKEN:-}" ] || exit 0
API="https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN"

if [ "${1:-}" = "--chat-id" ]; then
  curl -sS -m 30 "$API/getUpdates" | jq -r '.result[] | (.message // .channel_post) | .chat | "\(.id)\t\(.type)\t\(.title // .first_name // "")"' | sort -u
  exit 0
fi
[ -n "${TELEGRAM_CHAT_ID:-}" ] || exit 0
[ -d "$DIR" ] || exit 0
mkdir -p "$(dirname "$STATE")"; touch "$STATE"

# Aynı anda iki kopya çalışmasın (büyük yükleme bir dakikadan uzun sürebilir)
exec 9>"/tmp/ekran-telegram-$(id -u).lock"
flock -n 9 || exit 0

# Son 1 dakikada değişmemiş dosyalar: yüklemesi bitmiş demektir
find "$DIR" -maxdepth 1 -type f \( -iname '*.mp4' -o -iname '*.gif' -o -iname '*.png' \) -mmin +1 -printf '%T@\t%p\n' \
  | sort -n | cut -f2- | while IFS= read -r f; do
  name=$(basename "$f")
  grep -qxF "$name" "$STATE" && continue
  size=$(stat -c %s "$f")
  mb=$(awk -v s="$size" 'BEGIN { printf "%.1f", s / 1048576 }')
  caption="🎬 $name · $mb MB · $(hostname)"
  case "${name,,}" in
    *.png) ep=sendPhoto; field=photo ;;
    *.gif) ep=sendAnimation; field=animation ;;
    *)     ep=sendVideo; field=video ;;
  esac
  if [ "$size" -gt "$LIMIT" ]; then
    resp=$(curl -sS -m 30 "$API/sendMessage" --data-urlencode "chat_id=$TELEGRAM_CHAT_ID" \
      --data-urlencode "text=$caption — Telegram'ın 50 MB sınırını aşıyor; sunucuda: $f")
  else
    resp=$(curl -sS -m 600 "$API/$ep" -F "chat_id=$TELEGRAM_CHAT_ID" -F "caption=$caption" \
      -F "supports_streaming=true" -F "$field=@$f")
  fi
  if [ "$(printf '%s' "$resp" | jq -r '.ok' 2>/dev/null)" = "true" ]; then
    printf '%s\n' "$name" >> "$STATE"
    echo "$(date '+%F %T') gönderildi: $name"
  else
    echo "$(date '+%F %T') gönderilemedi: $name: $(printf '%s' "$resp" | jq -r '.description // .' 2>/dev/null | head -c 200)"
  fi
done
