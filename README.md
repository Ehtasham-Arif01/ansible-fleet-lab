# Ansible Fleet Lab

[![lint](https://github.com/Ehtasham-Arif01/ansible-fleet-lab/actions/workflows/lint.yml/badge.svg)](https://github.com/Ehtasham-Arif01/ansible-fleet-lab/actions/workflows/lint.yml)
![Ansible](https://img.shields.io/badge/Ansible-core%202.15%2B-EE0000?logo=ansible&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

Ansible turns **blank Ubuntu servers into a running, load-balanced web app**. It installs
and configures everything, with no manual steps. The "servers" are Docker containers
running systemd and SSH, so they behave like real VMs: the whole data centre runs on a
laptop.

The lab demonstrates the core ideas of configuration management:

- **Idempotency**: run the playbook twice and the second run changes nothing.
- **Roles and inventory**: one set of roles, many servers, grouped by job.
- **Templates and facts**: the same template renders different values on every host.
- **Secrets with Ansible Vault**: the Redis password lives encrypted in the repo.
- **Zero-downtime rolling updates**: `serial: 1` with a health gate on every server.
- **Scale-out**: add a server to the inventory, re-run, and the load balancer picks it up.
- **Self-healing and drift correction**: break things by hand, then let Ansible put them back.

## Screenshots

Every page shows which server answered, its release, facts gathered by Ansible, and visit
counters shared through Redis.

| Load-balanced: served by `web1` (v1) | Load-balanced: served by `web2` (v1) |
|:---:|:---:|
| ![web1 on v1](docs/images/v1-web1.png) | ![web2 on v1](docs/images/v1-web2.png) |
| **After the rolling update (v2)** | **Chaos: Redis stopped by hand** |
| ![web2 on v2 after the rolling update](docs/images/v2-web2.png) | ![Database unreachable](docs/images/db-down.png) |

A single run of `playbooks/site.yml` brings the database back: only the broken service reports `changed`.

## Architecture

```
                 http://localhost:8080
                          │
                  ┌───────▼───────┐
                  │  lb  (nginx)  │  172.30.10.10
                  └───┬───────┬───┘
            ┌─────────┘       └─────────┐
    ┌───────▼───────┐           ┌───────▼───────┐      ┌ ─ ─ ─ ─ ─ ─ ─ ┐
    │ web1          │           │ web2          │        web3 (spare)
    │ gunicorn+flask│           │ gunicorn+flask│      │ scale-out demo│
    └───────┬───────┘           └───────┬───────┘      └ ─ ─ ─ ─ ─ ─ ─ ┘
            └─────────┐       ┌─────────┘
                  ┌───▼───────▼───┐
                  │ db1  (redis)  │  172.30.10.20   shared visit counters
                  └───────────────┘
        network ansible-lab 172.30.10.0/24  ·  aptcache (apt-cacher-ng) 172.30.10.2
```

| Host   | Group           | Role(s)                 | What it runs                      |
|--------|-----------------|-------------------------|-----------------------------------|
| `lb`   | `loadbalancers` | `common`, `loadbalancer`| nginx, config generated from inventory |
| `web1`, `web2` (`web3`) | `webservers` | `common`, `webapp` | Flask app on gunicorn, managed by systemd |
| `db1`  | `databases`     | `common`, `redis`       | Redis with a password from the vault |

## Project layout

```
.
├── ansible.cfg                  # inventory, SSH key, vault file, performance settings
├── inventory/
│   ├── hosts.ini                # servers and groups
│   └── group_vars/all/
│       ├── main.yml             # app version, ports, packages ...
│       └── vault.yml            # encrypted secrets (ansible-vault)
├── playbooks/
│   ├── site.yml                 # blank servers -> full application
│   ├── rolling-update.yml       # one web server at a time, health-gated
│   └── health.yml               # read-only checks of the whole fleet
├── roles/
│   ├── common/                  # apt cache, base packages, motd
│   ├── redis/                   # database tier
│   ├── webapp/                  # Flask app, env file, systemd unit
│   └── loadbalancer/            # nginx upstream built from the inventory
├── lab/                         # the "data centre": Dockerfiles + compose
├── lab.sh                       # lab control: up | reset | scale | status | down | nuke
└── scripts/
    ├── watch.sh                 # live per-request view of the load balancer
    └── chaos.sh                 # break things on purpose (self-healing demo)
```

## Requirements

- Linux (or WSL2) with **Docker** and the **Docker Compose** plugin
- **Ansible** (ansible-core 2.15 or newer)
- `curl` and `jq` for `scripts/watch.sh`

```bash
ansible-galaxy collection install -r requirements.yml
```

## Quick start

```bash
git clone https://github.com/Ehtasham-Arif01/ansible-fleet-lab.git
cd ansible-fleet-lab

# 1. Secrets: the vault password is not in the repo, so create your own vault
echo 'choose-a-vault-password' > .vault_pass && chmod 600 .vault_pass
rm inventory/group_vars/all/vault.yml
ansible-vault create inventory/group_vars/all/vault.yml
#    contents:  vault_redis_password: "some-strong-password"

# 2. Start 4 blank servers (also generates the lab SSH key)
./lab.sh up

# 3. Configure everything
ansible all -m ping
ansible-playbook playbooks/site.yml

# 4. Open http://localhost:8080 and refresh: lb alternates between web1 and web2
ansible-playbook playbooks/health.yml
```

## Demo walkthrough

| Scenario | Commands |
|----------|----------|
| **Idempotency** | Run `ansible-playbook playbooks/site.yml` again. Every task reports `ok`, none `changed`. |
| **Dry run** | `ansible-playbook playbooks/site.yml --check --diff` |
| **Rolling update** | Start `./scripts/watch.sh` in a second terminal. Set `app_version: v2` in `inventory/group_vars/all/main.yml`, then run `ansible-playbook playbooks/rolling-update.yml`. Requests turn from blue to green one server at a time, with no failed requests. |
| **Scale-out** | `./lab.sh scale`, uncomment `web3` in `inventory/hosts.ini`, then `ansible-playbook playbooks/site.yml`. nginx now balances over three servers. |
| **Self-healing** | `./scripts/chaos.sh all` (or `stop-db`, `stop-app web1`, `delete-code web2`, `break-lb`, `drift`), then `ansible-playbook playbooks/site.yml`. Only the broken parts report `changed`. |
| **Targeting** | `--tags web`, `--tags lb`, `--limit web2` |
| **Reset** | `./lab.sh reset` gives fresh blank servers and restores the demo's starting state. |

## Lab commands

```
./lab.sh up      build images (first time) and start blank servers
./lab.sh reset   recreate all servers, restore demo state (web3 out, app_version v1)
./lab.sh scale   start the spare server web3
./lab.sh status  list servers and whether SSH answers
./lab.sh down    stop and delete the servers
./lab.sh nuke    down + delete images and the package cache
```

Shell into any server with `ssh -F .ssh/config web1`.

## Security notes

- `.vault_pass` and the lab SSH key (`.ssh/demo_key`) are **git-ignored** and never committed.
- Tasks that handle the Redis password use `diff: false` and loop labels, so the
  password never appears in output.
- `host_key_checking = False` and the privileged containers are **for the lab only**.
  Don't copy them to real infrastructure.

## License

[MIT](LICENSE) © Ehtasham Arif
