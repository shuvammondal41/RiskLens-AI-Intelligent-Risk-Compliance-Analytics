# syntax=docker/dockerfile:1
# New clusters only. Restore a logical backup into a fresh volume when moving
# from Debian (different postgres UID, locale implementation and collation).
FROM postgres:17.12-alpine3.25@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325 AS base
RUN apk upgrade --no-cache && rm /usr/local/bin/gosu

FROM base AS vector
# pgvector v1.0.0. Use the server's own pg_config and portable CPU flags.
ADD https://github.com/pgvector/pgvector.git#5ffa949c3f286ec8fe3b37ec4c17dd24d2522afc /src
WORKDIR /src
# On ARM musl, GCC supports _Float16 but the system float.h lacks FLT16_MAX.
RUN set -eu; \
    apk add --no-cache build-base; \
    flags=""; \
    if [ "$(uname -m)" = aarch64 ]; then flags="-DFLT16_MAX=__FLT16_MAX__"; fi; \
    make OPTFLAGS="$flags" with_llvm=no && \
    make OPTFLAGS="$flags" with_llvm=no DESTDIR=/vector install

FROM base AS runtime
COPY --from=vector /vector/ /
USER postgres
