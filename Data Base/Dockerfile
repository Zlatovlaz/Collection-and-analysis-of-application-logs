
FROM rust:1.85-slim AS builder
WORKDIR /app

# Copy dependency manifests
COPY Cargo.toml Cargo.lock ./

# Cache dependencies
RUN mkdir src && echo "fn main(){}" > src/main.rs && cargo build --release || true

# Build application
COPY src ./src
RUN cargo build --release

FROM debian:bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=builder /app/target/release/log-db /usr/local/bin/log-db

ENV DB_BIND=0.0.0.0:8081
EXPOSE 8081

CMD ["log-db"]

