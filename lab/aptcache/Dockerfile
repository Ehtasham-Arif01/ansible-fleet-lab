# Local apt cache for the lab
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends apt-cacher-ng \
 && apt-get clean && rm -rf /var/lib/apt/lists/* \
 && echo "PassThroughPattern: .*" >> /etc/apt-cacher-ng/acng.conf
EXPOSE 3142
CMD ["/usr/sbin/apt-cacher-ng", "-c", "/etc/apt-cacher-ng", "ForeGround=1"]
