#!/usr/bin/env bash
# Break servers on purpose, then fix them with site.yml
set -euo pipefail
run() { echo "  [$1] $2"; docker exec "$1" bash -c "$2"; }
case "${1:-}" in
  stop-app)    run "${2:-web1}" "systemctl stop fleetapp" ;;
  stop-db)     run db1 "systemctl stop redis-server" ;;
  delete-code) run "${2:-web2}" "rm -f /opt/fleetapp/app.py && systemctl restart fleetapp || true" ;;
  break-lb)    run lb "rm -f /etc/nginx/conf.d/fleet.conf && systemctl reload nginx" ;;
  drift)       run lb "sed -i '/# web2\$/d' /etc/nginx/conf.d/fleet.conf && echo '# temporary hotfix, do not touch' >> /etc/motd && systemctl reload nginx"
               run web1 "sed -i 's/^APP_TAGLINE=.*/APP_TAGLINE=hacked by hand on the server!/' /etc/fleetapp/app.env && systemctl restart fleetapp" ;;
  all)         "$0" drift; "$0" stop-db; "$0" delete-code web2 ;;
  *) echo "usage: $0 {stop-app [host]|stop-db|delete-code [host]|break-lb|drift|all}"; exit 1 ;;
esac
echo "done - now look at the site, then run the playbook."
