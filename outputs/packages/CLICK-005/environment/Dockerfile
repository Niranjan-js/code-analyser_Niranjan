FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

LABEL task_id="CLICK-005"
LABEL repo="https://github.com/pallets/click.git"
LABEL base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory /repo

RUN (git clone --filter=blob:none --no-checkout https://github.com/pallets/click.git /repo || git clone --no-checkout https://github.com/pallets/click.git /repo)
WORKDIR /repo
RUN git checkout --detach cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 && git status --short

RUN pip install --no-cache-dir flit_core==3.12.0 pytest==9.0.2 && \
    pip install --no-cache-dir --no-build-isolation --no-deps -e .

# Non-root agent user owns /repo while verifier keeps root access for /logs/verifier
RUN useradd -m -u 1000 agent && \
    chown -R agent:agent /repo && \
    mkdir -p /logs/verifier && chmod 777 /logs/verifier

# Verify baseline upstream tests pass inside the container
RUN python -m pytest -q --tb=short --no-header
