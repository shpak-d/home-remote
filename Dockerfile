ARG PYTHON_IMAGE=python:3.12.16-slim-bookworm
FROM ${PYTHON_IMAGE} AS builder
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev linux-libc-dev \
    && rm -rf /var/lib/apt/lists/*
COPY requirements-build.txt requirements.txt /build/
RUN python -m pip install --no-cache-dir --require-hashes -r /build/requirements-build.txt \
    && python -m pip wheel --no-cache-dir --no-deps --no-build-isolation \
       --require-hashes --wheel-dir /wheels -r /build/requirements.txt

FROM builder AS tests
COPY requirements-test.txt /build/requirements-test.txt
RUN python -m pip install --no-index --no-cache-dir --no-deps /wheels/*.whl \
    && python -m pip install --no-cache-dir --require-hashes -r /build/requirements-test.txt
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
WORKDIR /app
COPY --chown=10001:10001 . /app
USER 10001:10001
CMD ["python", "-m", "unittest", "discover", "-s", "tests", "-v"]

FROM ${PYTHON_IMAGE} AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src
COPY --from=builder /wheels /wheels
RUN python -m pip install --no-index --no-cache-dir --no-deps /wheels/*.whl \
    && rm -rf /wheels \
    && groupadd --gid 10001 home-remote \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin home-remote \
    && mkdir /data && chown 10001:10001 /data && chmod 700 /data
WORKDIR /app
COPY --chown=10001:10001 src /app/src
COPY --chown=10001:10001 tests /app/tests
COPY LICENSE THIRD_PARTY_NOTICES.md /app/
COPY licenses /app/licenses
USER 10001:10001
ENTRYPOINT ["python", "-m", "home_remote"]
CMD ["serve"]
