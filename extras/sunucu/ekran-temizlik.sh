#!/usr/bin/env bash
# ekran-videolar klasöründe GÜN günden eski dosyaları siler (varsayılan 30).
# Yalnız klasörün kendisine bakar: alt klasörler (ör. arsiv/) hiç silinmez.
#   ekran-temizlik.sh            sil
#   ekran-temizlik.sh --dene     yalnız listele, silme
set -u
DIR="${EKRAN_DIR:-$HOME/ekran-videolar}"
DAYS="${EKRAN_KEEP_DAYS:-30}"
STATE="$HOME/.local/state/ekran-telegram.sent"
[ -d "$DIR" ] || exit 0

if [ "${1:-}" = "--dene" ]; then
  find "$DIR" -maxdepth 1 -type f -mtime +"$DAYS" -printf '%TY-%Tm-%Td  %s bayt  %f\n'
  exit 0
fi
n=0
while IFS= read -r -d '' f; do
  rm -f -- "$f" && n=$((n + 1))
done < <(find "$DIR" -maxdepth 1 -type f -mtime +"$DAYS" -print0)
# Telegram kaydından artık olmayan dosyaları çıkar (dosya şişmesin)
if [ -f "$STATE" ]; then
  tmp=$(mktemp)
  while IFS= read -r name; do [ -e "$DIR/$name" ] && printf '%s\n' "$name"; done < "$STATE" > "$tmp"
  mv "$tmp" "$STATE"
fi
echo "$(date '+%F %T') $n dosya silindi ($DAYS günden eski)"
