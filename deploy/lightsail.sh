#!/bin/bash
# Run as root on a fresh Ubuntu 24.04 Lightsail VM after the app installer.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get install -y nginx python3-venv cron
rm -f /etc/nginx/sites-enabled/default
install -d /var/www/acme
cat >/etc/nginx/sites-available/clauseiq <<'NGINX'
limit_req_zone $binary_remote_addr zone=queries:1m rate=10r/m;
server {
    listen 80;
    listen [::]:80;
    access_log off;
    location /.well-known/acme-challenge/ { root /var/www/acme; }
    location / { return 404; }
}
NGINX
ln -sfn /etc/nginx/sites-available/clauseiq /etc/nginx/sites-enabled/clauseiq
nginx -t
systemctl enable --now nginx
systemctl reload nginx
python3 -m venv /opt/acme
/opt/acme/bin/pip install 'certbot>=5.4,<7'
token=$(curl -fsS --retry 3 -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 90')
ip=$(curl -fsS --retry 3 -H "X-aws-ec2-metadata-token: $token" http://169.254.169.254/latest/meta-data/public-ipv4)
python3 -c 'import ipaddress, sys; assert ipaddress.IPv4Address(sys.argv[1]).is_global' "$ip"
/opt/acme/bin/certbot certonly --webroot -w /var/www/acme --non-interactive --agree-tos --register-unsafely-without-email --preferred-profile shortlived --ip-address "$ip" --cert-name clauseiq --keep-until-expiring
cat >>/etc/nginx/sites-available/clauseiq <<'NGINX'
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    ssl_certificate /etc/letsencrypt/live/clauseiq/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/clauseiq/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    access_log off;
    error_log /var/log/nginx/clauseiq.error.log crit;
    client_max_body_size 5m;
    add_header X-Frame-Options DENY always;
    add_header X-Content-Type-Options nosniff always;
    add_header Referrer-Policy no-referrer always;
    add_header Cache-Control no-store always;
    location = / { proxy_pass http://127.0.0.1:8001; }
    location = /health { proxy_pass http://127.0.0.1:8001; }
    location = /docs { proxy_pass http://127.0.0.1:8001; }
    location = /openapi.json { proxy_pass http://127.0.0.1:8001; }
    location = /api/v1/upload {
        limit_req zone=queries burst=4 nodelay;
        limit_req_status 429;
        proxy_read_timeout 180s;
        proxy_pass http://127.0.0.1:8001;
    }
    location / { return 404; }
}
NGINX
nginx -t
systemctl reload nginx
echo '17 0,12 * * * root /opt/acme/bin/certbot renew -q --deploy-hook "systemctl reload nginx"' >/etc/cron.d/clauseiq
systemctl enable --now cron
