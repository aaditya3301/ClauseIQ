#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if (( EUID != 0 )); then echo "Run sudo bash deploy/install.sh"; exit 1; fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3-venv curl ca-certificates
getent passwd clauseiq >/dev/null || useradd --system --user-group --no-create-home --shell /usr/sbin/nologin clauseiq
root=/opt/clauseiq
install -d -m 755 "$root"
release=$(mktemp -d "$root/release.XXXXXXXX")
chmod 755 "$release"
install -m 644 main.py config.py document_processor.py vector_store.py llm_processor.py index.html requirements.txt test_api.py "$release/"
python3 -m venv "$release/venv"
"$release/venv/bin/python" -m pip install --disable-pip-version-check -r "$release/requirements.txt"
(cd "$release" && runuser -u clauseiq -- ./venv/bin/python -m unittest -v)
if [[ ! -e /etc/clauseiq.env ]]; then
  (umask 077; python3 -c 'import secrets; print("API_TOKEN="+secrets.token_urlsafe(32))' > /etc/clauseiq.env)
fi
chmod 600 /etc/clauseiq.env
previous=$(readlink "$root/current" || true)
if [[ -n $previous ]]; then ln -sfn "$previous" "$root/previous"; fi
install -m 644 deploy/clauseiq.service /etc/systemd/system/clauseiq.service
ln -sfn "$release" "$root/current"
systemctl daemon-reload
systemctl enable clauseiq
systemctl restart clauseiq
for attempt in {1..20}; do
  if curl -fsS http://127.0.0.1:8001/health 2>/dev/null | grep -q '"status":"ready"'; then
    echo "ClauseIQ ready on localhost:8001. Token stored in /etc/clauseiq.env."
    exit 0
  fi
  sleep 1
done
if [[ -n $previous ]]; then
  ln -sfn "$previous" "$root/current"
  systemctl restart clauseiq
fi
echo "Startup failed. Inspect journalctl -u clauseiq." >&2
exit 1
