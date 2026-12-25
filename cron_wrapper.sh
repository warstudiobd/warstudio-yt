#!/data/data/com.termux/files/usr/bin/bash
set -u
cd /data/data/com.termux/files/home/warstudio_yt || exit 1

[ -f /data/data/com.termux/files/home/meta_env.sh ] && . /data/data/com.termux/files/home/meta_env.sh
if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

export GEMINI_MODEL="${GEMINI_MODEL:-gemini-2.5-flash}"
PY="/data/data/com.termux/files/usr/bin/python"

if [ -z "${GEMINI_API_KEY:-}" ] && [ -z "${OPENROUTER_API_KEY:-}" ] && [ -z "${GROQ_API_KEY:-}" ]; then
  echo "[ERROR] No LLM API key set (GEMINI / OPENROUTER / GROQ)" >> /data/data/com.termux/files/home/warstudio_yt/cron.log
  exit 1
fi

"$PY" run_daily.py >> /data/data/com.termux/files/home/warstudio_yt/cron.log 2>&1 || echo "[WARN] run_daily.py exited $?" >> /data/data/com.termux/files/home/warstudio_yt/cron.log
"$PY" fb_post.py >> /data/data/com.termux/files/home/warstudio_yt/fb_cron.log 2>&1 || echo "[WARN] fb_post.py exited $?" >> /data/data/com.termux/files/home/warstudio_yt/fb_cron.log
