# Copy this machine's Claude Code transcripts into ~/claude-sessions/<host>/, which Syncthing
# shares with the other machines. rsync never deletes here, so the archive outlives Claude's
# own cleanup. Each host writes only its own subfolder, so Syncthing never sees conflicts.
# macOS renames its network hostname on a name clash (Monicas-MacBook-Pro-3), which split
# one Mac's archive into two folders. LocalHostName stays fixed.
if [ "$(uname)" = Darwin ]; then
  host=$(/usr/sbin/scutil --get LocalHostName)
else
  host=$(hostname -s)
fi
host=$(echo "$host" | tr '[:upper:]' '[:lower:]')
dst="$HOME/claude-sessions/$host"
mkdir -p "$dst"

for src in projects plans history.jsonl; do
  if [ -e "$HOME/.claude/$src" ]; then
    rsync -a "$HOME/.claude/$src" "$dst/"
  fi
done
