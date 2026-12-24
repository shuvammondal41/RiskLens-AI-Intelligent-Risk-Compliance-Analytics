# syntax=docker/dockerfile:1
# New clusters only. Restore a logical backup into a fresh volume when moving
# from Debian (different postgres UID, locale implementation and collation).
FROM postgres:17.12-alpine3.25@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325 AS base
RUN apk upgrade --no-cache && rm /usr/local/bin/gosu

FROM base AS vector
# pgvector v0.8.7. Use the server's own pg_config and portable CPU flags.
ADD https://github.com/pgvector/pgvector.git#f37c13f68b57d2c3472b2214fbcff699d6d34876 /src
WORKDIR /src
RUN apk add --no-cache build-base && \
    make OPTFLAGS="" with_llvm=no && \
    make OPTFLAGS="" with_llvm=no DESTDIR=/vector install

FROM base AS runtime
COPY --from=vector /vector/ /
USER postgres
