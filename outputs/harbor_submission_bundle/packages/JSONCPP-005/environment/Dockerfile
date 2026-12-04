FROM debian:bookworm-slim

LABEL task_id="JSONCPP-005"
LABEL repo="https://github.com/open-source-parsers/jsoncpp.git"
LABEL base_commit="89e2973c754a9c02a49974d839779b151e95afd6"

RUN apt-get update && apt-get install -y --no-install-recommends \
    git ca-certificates build-essential cmake ninja-build python3 \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory /repo

RUN (git clone --filter=blob:none --no-checkout https://github.com/open-source-parsers/jsoncpp.git /repo || git clone --no-checkout https://github.com/open-source-parsers/jsoncpp.git /repo)
WORKDIR /repo
RUN git checkout --detach 89e2973c754a9c02a49974d839779b151e95afd6 && git status --short

RUN useradd -m -u 1000 agent && \
    chown -R agent:agent /repo && \
    mkdir -p /logs/verifier && chmod 777 /logs/verifier

# Verify baseline JsonCpp CMake build & unit tests pass inside container
RUN cmake -S /repo -B /tmp/jcpp_baseline -G Ninja -DBUILD_OBJECT_LIBS=OFF -DJSONCPP_WITH_TESTS=ON -DJSONCPP_WITH_POST_BUILD_UNITTEST=OFF -DJSONCPP_WITH_WARNING_AS_ERROR=OFF -DCMAKE_BUILD_TYPE=Release && \
    cmake --build /tmp/jcpp_baseline --parallel && \
    ctest --test-dir /tmp/jcpp_baseline -R "jsoncpp_test" --output-on-failure && \
    rm -rf /tmp/jcpp_baseline
