FROM node:22-bookworm-slim

LABEL task_id="ZOD-005"
LABEL repo="https://github.com/colinhacks/zod.git"
LABEL base_commit="e30870369d5b8f31ff4d0130d4439fd997deb523"

RUN apt-get update && apt-get install -y --no-install-recommends \
    git ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory /repo

RUN (git clone --filter=blob:none --no-checkout https://github.com/colinhacks/zod.git /repo || git clone --no-checkout https://github.com/colinhacks/zod.git /repo)
WORKDIR /repo
RUN git checkout --detach e30870369d5b8f31ff4d0130d4439fd997deb523 && git status --short

RUN npm ci --no-audit --no-fund --ignore-scripts

# Ensure uid 1000 user exists cleanly without colliding with node's uid 1000
RUN id -u agent >/dev/null 2>&1 || (usermod -l agent -d /home/agent -m node 2>/dev/null || useradd -m -u 1001 agent) && \
    chown -R 1000:1000 /repo && \
    mkdir -p /logs/verifier && chmod 777 /logs/verifier

# Verify baseline Vitest suite passes inside the container
RUN npx --no-install vitest run --config configs/vitest.config.ts
