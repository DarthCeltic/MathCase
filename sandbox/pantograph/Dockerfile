# syntax=docker/dockerfile:1.7
ARG MATHCASE_BASE_IMAGE=mathcase/lean-snapshot:89e134e2914461ec-20261021T031907.832747000Z
FROM ${MATHCASE_BASE_IMAGE}

ARG PANTOGRAPH_SOURCE_COMMIT=f8aee320ee5550ea2677e414534618a61e7e1497
ARG PANTOGRAPH_LEAN_SOURCE_COMMIT=92d4818a4b343d7be293731e03359a19e8082626
ARG POETRY_CORE_VERSION=2.2.1

USER root
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --no-checkout https://github.com/stanford-centaur/PyPantograph.git /tmp/PyPantograph \
    && git -C /tmp/PyPantograph checkout --detach "${PANTOGRAPH_SOURCE_COMMIT}" \
    && test "$(git -C /tmp/PyPantograph rev-parse HEAD)" = "${PANTOGRAPH_SOURCE_COMMIT}" \
    && rm -rf /tmp/PyPantograph/src \
    && git clone --no-checkout https://github.com/leanprover/Pantograph.git /tmp/PyPantograph/src \
    && git -C /tmp/PyPantograph/src fetch --depth=1 origin "${PANTOGRAPH_LEAN_SOURCE_COMMIT}" \
    && git -C /tmp/PyPantograph/src checkout --detach "${PANTOGRAPH_LEAN_SOURCE_COMMIT}" \
    && test "$(git -C /tmp/PyPantograph/src rev-parse HEAD)" = "${PANTOGRAPH_LEAN_SOURCE_COMMIT}" \
    && python3 -m venv /opt/mathcase-pantograph \
    && /opt/mathcase-pantograph/bin/python -m pip install --disable-pip-version-check --no-cache-dir "poetry-core==${POETRY_CORE_VERSION}" \
    && /opt/mathcase-pantograph/bin/python -m pip install --disable-pip-version-check --no-cache-dir --no-deps --no-build-isolation /tmp/PyPantograph \
    && mkdir -p /usr/share/licenses/mathcase-pantograph /usr/share/licenses/pantograph \
    && cp /tmp/PyPantograph/LICENSE /usr/share/licenses/mathcase-pantograph/LICENSE \
    && cp /tmp/PyPantograph/src/LICENSE /usr/share/licenses/pantograph/LICENSE \
    && printf '%s\n' "${PANTOGRAPH_SOURCE_COMMIT}" > /usr/share/mathcase-pantograph-source-commit.txt \
    && printf '%s\n' "${PANTOGRAPH_LEAN_SOURCE_COMMIT}" > /usr/share/pantograph-source-commit.txt \
    && rm -rf /tmp/PyPantograph

ENV HOME=/tmp \
    DEBIAN_FRONTEND= \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/mathcase-pantograph/bin:/opt/lean/bin:${PATH}" \
    MATHCASE_PANTOGRAPH_SOURCE_COMMIT=${PANTOGRAPH_SOURCE_COMMIT}

LABEL org.opencontainers.image.source="https://github.com/stanford-centaur/PyPantograph" \
    org.opencontainers.image.revision="${PANTOGRAPH_SOURCE_COMMIT}" \
    org.opencontainers.image.licenses="Apache-2.0"

USER 65532:65532
WORKDIR /mathcase/app
ENTRYPOINT ["/opt/mathcase-pantograph/bin/python"]
