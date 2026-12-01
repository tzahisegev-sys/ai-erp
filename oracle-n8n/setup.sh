#!/usr/bin/env bash
# Runs ON the Oracle Ubuntu VM (as the ubuntu user, uses sudo).
# Installs Docker, opens 80/443 in Oracle's iptables, adds swap, prepares /opt/n8n
# with a fresh encryption key and an sslip.io hostname, then starts n8n + Caddy.
# Expects docker-compose.yml, Caddyfile and .env.example in ~/oracle-n8n/.
set -euo pipefail
SRC="$HOME/oracle-n8n"
DATA=/opt/n8n
SSL_EMAIL="${SSL_EMAIL:-}"

echo "== OS"; . /etc/os-release; echo "$PRETTY_NAME ($(uname -m))"

echo "== Swap (helps on 1GB Micro shapes)"
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile >/dev/null && sudo swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "== Docker"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi
sudo docker --version; sudo docker compose version

echo "== Host firewall: only Oracle images REJECT 80/443 by default (AWS uses the security group)"
if sudo iptables -S INPUT 2>/dev/null | grep -q -- '-j REJECT'; then
  for p in 80 443; do
    sudo iptables -C INPUT -p tcp -m state --state NEW --dport $p -j ACCEPT 2>/dev/null \
      || sudo iptables -I INPUT 1 -p tcp -m state --state NEW --dport $p -j ACCEPT
  done
  command -v netfilter-persistent >/dev/null && sudo netfilter-persistent save || true
fi

echo "== Project in $DATA"
sudo mkdir -p "$DATA/caddy_config" "$DATA/local_files"
sudo cp "$SRC/docker-compose.yml" "$DATA/docker-compose.yml"
sudo cp "$SRC/Caddyfile" "$DATA/caddy_config/Caddyfile"
sudo chown -R 1000:1000 "$DATA/local_files"

if [ ! -f "$DATA/.env" ]; then
  IP=$(curl -fsS https://ifconfig.me)
  DOM="$(echo "$IP" | tr . -).sslip.io"
  KEY=$(openssl rand -base64 32)
  sudo cp "$SRC/.env.example" "$DATA/.env"
  sudo sed -i \
    -e "s|^DOMAIN_NAME=.*|DOMAIN_NAME=$DOM|" \
    -e "s|^SUBDOMAIN=.*|SUBDOMAIN=n8n|" \
    -e "s|^SSL_EMAIL=.*|SSL_EMAIL=$SSL_EMAIL|" \
    -e "s|^N8N_ENCRYPTION_KEY=.*|N8N_ENCRYPTION_KEY=$KEY|" "$DATA/.env"
  sudo chmod 600 "$DATA/.env"
fi
if sudo grep -q REPLACE_WITH_ "$DATA/.env"; then echo "placeholder left in .env"; exit 1; fi

echo "== Launch"
cd "$DATA" && sudo docker compose up -d
sudo docker compose ps
echo "URL: https://$(sudo grep ^SUBDOMAIN= .env | cut -d= -f2).$(sudo grep ^DOMAIN_NAME= .env | cut -d= -f2)"
