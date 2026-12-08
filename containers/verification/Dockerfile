ARG BASE_IMAGE
FROM ${BASE_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 UV_CACHE_DIR=/tmp/uv-cache UV_PYTHON_DOWNLOADS=never
WORKDIR /opt/repo
COPY . .
RUN python -m pip install --no-cache-dir uv==0.12.19 \
    && uv sync --locked --python /usr/local/bin/python \
    && uv build --all-packages --no-build-isolation \
    && uv export --locked --no-dev --no-emit-workspace --no-hashes --output-file /opt/runtime-requirements.txt
RUN python -m pip download --only-binary=:all: -r /opt/runtime-requirements.txt -d /opt/runtime-wheels
USER 10001:10001
CMD ["bash", "scripts/check_container.sh"]
