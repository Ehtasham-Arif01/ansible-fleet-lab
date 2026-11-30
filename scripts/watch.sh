#!/usr/bin/env bash
# Live request view of the load balancer; Ctrl+C prints a summary
URL=${1:-http://localhost:8080/api}
ok=0; err=0; declare -A seen
summary() {
  echo; echo "-----------------------------------------------"
  echo " requests: $((ok + err))   ok: $ok   FAILED: $err"
  for s in "${!seen[@]}"; do echo " $s: ${seen[$s]}"; done | sort
  exit 0
}
trap summary INT
while true; do
  t=$(date +%T)
  if out=$(curl -s -m 2 -f "$URL"); then
    ok=$((ok + 1))
    srv=$(jq -r .server <<<"$out"); ver=$(jq -r .version <<<"$out"); db=$(jq -r .db_ok <<<"$out")
    seen["$srv $ver"]=$(( ${seen["$srv $ver"]:-0} + 1 ))
    case $ver in v1) c='\e[1;34m' ;; v2) c='\e[1;32m' ;; *) c='\e[1;35m' ;; esac
    [[ $db == true ]] && dbs='db ok' || dbs=$'\e[1;31mDB DOWN\e[0m'
    printf "%s  ${c}%-5s %-3s\e[0m  %s\n" "$t" "$srv" "$ver" "$dbs"
  else
    err=$((err + 1))
    printf "%s  \e[1;41m REQUEST FAILED \e[0m\n" "$t"
  fi
  sleep 0.3
done
