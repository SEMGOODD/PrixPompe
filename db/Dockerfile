FROM postgis/postgis:17-3.7

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl gnupg ca-certificates \
 && . /etc/os-release \
 && echo "deb https://packagecloud.io/timescale/timescaledb/debian/ ${VERSION_CODENAME} main" \
      > /etc/apt/sources.list.d/timescaledb.list \
 && curl -fsSL https://packagecloud.io/timescale/timescaledb/gpgkey \
      | gpg --dearmor -o /etc/apt/trusted.gpg.d/timescaledb.gpg \
 && apt-get update \
 && apt-get install -y --no-install-recommends timescaledb-2-postgresql-17 \
 && apt-get upgrade -y \
 && apt-get purge -y curl gnupg \
 && apt-get autoremove -y \
 && rm -rf /var/lib/apt/lists/*

RUN echo "shared_preload_libraries = 'timescaledb'" \
      >> /usr/share/postgresql/postgresql.conf.sample
      
COPY init/ /docker-entrypoint-initdb.d/

RUN rm /usr/local/bin/gosu
USER postgres