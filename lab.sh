#!/usr/bin/env bash
# Lab control: up | reset | scale | status | down | nuke
set -euo pipefail
cd "$(dirname "$0")"

KEY=.ssh/demo_key
COMPOSE=(docker compose -f lab/compose.yml)
NODES=(lb web1 web2 db1)

need_key() {
  if [[ ! -f $KEY ]]; then
    mkdir -p .ssh && chmod 700 .ssh
    ssh-keygen -q -t ed25519 -N '' -C ansible-demo -f "$KEY"
    echo "created SSH key $KEY"
  fi
  cp "$KEY.pub" lab/node/authorized_keys
}

wait_ssh() {
  local ip
  for ip in "$@"; do
    printf 'waiting for SSH on %-14s' "$ip"
    for _ in $(seq 1 60); do
      if ssh -q -i "$KEY" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
           -o ConnectTimeout=2 "devops@$ip" true 2>/dev/null; then echo ' ready'; continue 2; fi
      sleep 1; printf '.'
    done
    echo ' TIMEOUT'; exit 1
  done
}

status() {
  printf '%-8s %-14s %-10s %s\n' SERVER IP CONTAINER SSH
  for n in lb web1 web2 web3 db1; do
    ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$n" 2>/dev/null || true)
    st=$(docker inspect -f '{{.State.Status}}' "$n" 2>/dev/null || echo absent)
    ssh_ok=-
    [[ -n $ip ]] && ssh -q -i "$KEY" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
        -o ConnectTimeout=2 "devops@$ip" true 2>/dev/null && ssh_ok=yes
    printf '%-8s %-14s %-10s %s\n' "$n" "${ip:--}" "$st" "$ssh_ok"
  done
}

case "${1:-}" in
  up)
    need_key
    docker build -q -t ansible-lab-node:latest lab/node >/dev/null
    docker build -q -t ansible-lab-aptcache:latest lab/aptcache >/dev/null
    "${COMPOSE[@]}" up -d
    wait_ssh 172.30.10.10 172.30.10.11 172.30.10.12 172.30.10.20
    echo; echo "Lab is up: 4 blank servers. Nothing is installed on them yet."
    ;;
  reset)
    need_key
    "${COMPOSE[@]}" --profile scale rm -sf "${NODES[@]}" web3 >/dev/null 2>&1 || true
    "${COMPOSE[@]}" up -d
    wait_ssh 172.30.10.10 172.30.10.11 172.30.10.12 172.30.10.20
    sed -i 's/^web3 /# web3 /' inventory/hosts.ini
    sed -i 's/^app_version: .*/app_version: v1/' inventory/group_vars/all/main.yml
    echo; echo "Fresh blank servers. Demo state restored: web3 out of the inventory, app_version v1."
    ;;
  scale)
    need_key
    "${COMPOSE[@]}" --profile scale up -d web3
    wait_ssh 172.30.10.13
    echo; echo "web3 is up (blank). Now uncomment web3 in inventory/hosts.ini and run site.yml."
    ;;
  status) status ;;
  down)   "${COMPOSE[@]}" --profile scale down ;;
  nuke)   "${COMPOSE[@]}" --profile scale down -v --rmi local ;;
  *) echo "usage: $0 {up|reset|scale|status|down|nuke}"; exit 1 ;;
esac
