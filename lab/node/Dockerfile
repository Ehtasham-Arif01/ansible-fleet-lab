# Blank server: systemd, SSH, Python and a sudo user
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    container=docker

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      systemd systemd-sysv dbus openssh-server sudo python3 python3-apt \
      iproute2 iputils-ping ca-certificates \
 && apt-get clean \
 && rm -f /lib/systemd/system/multi-user.target.wants/* \
          /etc/systemd/system/*.wants/* \
          /lib/systemd/system/local-fs.target.wants/* \
          /lib/systemd/system/sockets.target.wants/*udev* \
          /lib/systemd/system/sockets.target.wants/*initctl* \
          /lib/systemd/system/sysinit.target.wants/systemd-tmpfiles-setup* \
 && systemctl enable ssh.service \
 && systemctl mask systemd-logind.service getty.target console-getty.service

RUN useradd -m -s /bin/bash devops \
 && echo 'devops ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/devops \
 && chmod 0440 /etc/sudoers.d/devops \
 && install -d -m 700 -o devops -g devops /home/devops/.ssh \
 && printf 'PasswordAuthentication no\nPermitRootLogin no\n' > /etc/ssh/sshd_config.d/10-lab.conf

# Bake package lists into the image
RUN apt-get update

COPY --chown=devops:devops authorized_keys /home/devops/.ssh/authorized_keys
RUN chmod 600 /home/devops/.ssh/authorized_keys

STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
