FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.23 /uv /usr/local/bin/uv

WORKDIR /app

COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint
COPY pyproject.toml uv.lock ./
COPY vendor/ vendor/

RUN uv sync --no-install-project --locked --group notebooks

ENV PATH="/app/.venv/bin:$PATH"

WORKDIR /notebooks

EXPOSE 8888

ENTRYPOINT ["/usr/local/bin/entrypoint"]

CMD ["jupyter", "lab",  \
     "--ip=0.0.0.0",    \
     "--port=8888",     \
     "--no-browser",    \
     "--allow-root"]
