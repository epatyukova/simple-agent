FROM pgvector/pgvector:pg18

# Pagila v4.1.2; keep the license alongside the unchanged core dump files.
ADD --checksum=sha256:dcc10ac50b94172e627f7a5ec9c08f9e4568e6dd51a952f96ec09506f70163fb \
    https://raw.githubusercontent.com/devrimgunduz/pagila/6ea53f812254c91a602f61c0ef62beca3fa676b1/LICENSE.txt /opt/pagila/LICENSE.txt
ADD --checksum=sha256:071ee940a73c8f4fad2997185788065291607e2c55559e3747959e8275391536 \
    https://raw.githubusercontent.com/devrimgunduz/pagila/6ea53f812254c91a602f61c0ef62beca3fa676b1/pagila-schema.sql /opt/pagila/pagila-schema.sql
ADD --checksum=sha256:a88efa94c7ae8bc9cf55def4efc9f164d064d5b9cd93f11719ba3b5ace1602f7 \
    https://raw.githubusercontent.com/devrimgunduz/pagila/6ea53f812254c91a602f61c0ef62beca3fa676b1/pagila-data.sql /opt/pagila/pagila-data.sql
RUN chmod 644 /opt/pagila/*

COPY init/01-pagila.sql /docker-entrypoint-initdb.d/
