FROM rust:1-slim-bookworm AS builder
WORKDIR /app

# Cache dependencies. Cargo.lock is copied and builds use --locked so the
# image builds reproducibly with the pinned dependency versions (the lock
# requires a current rustc; rust:1 tracks stable).
COPY Cargo.toml Cargo.lock ./
RUN mkdir src && echo "fn main(){}" > src/main.rs && cargo build --release --locked || true

COPY src ./src
RUN touch src/main.rs && cargo build --release --locked

FROM debian:bookworm-slim
# curl is only used by the compose healthcheck against GET /health.
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=builder /app/target/release/log-db /usr/local/bin/log-db
ENV DB_BIND=0.0.0.0:8081
EXPOSE 8081
CMD ["log-db"]
