#!/bin/bash
set -eu
cd "$(dirname "$0")"
read -rsp 'DeepSeek API Key (hidden, Enter to confirm): ' key
echo
[[ $key =~ ^sk-[a-zA-Z0-9_-]+$ ]] || exit 1
umask 077
file=$(mktemp /run/viz-key.XXXXXXXX)
trap 'rm -f "$file"' EXIT
printf 'DEEPSEEK_API_KEY=%s\n' "$key" > "$file"
unset key
systemctl stop viz-web || true
systemd-run --collect --unit=viz-web --uid=nobody --working-directory="$PWD" -p EnvironmentFile="$file" --setenv="P3_TRACE_DIR=$(realpath ../project3/results/traces)" --setenv="SDNVIZ_SPEC=$PWD/run/wsl-grid.json" /opt/sdn-viz/bin/python app.py --host 127.0.0.1 --port 8000
sleep 2
curl -fsS localhost:8000/api/ai/status
