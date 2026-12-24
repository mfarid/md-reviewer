FROM --platform=$BUILDPLATFORM node:24-bookworm-slim@sha256:b8ef318092bacd1c39b6c63bd42e4b517f26858d5103f88c9f91bd05a5c7745a AS frontend
WORKDIR /web
COPY web/package*.json ./
RUN npm ci --no-fund --no-audit
COPY web/index.html web/tsconfig.json web/vite.config.ts ./
COPY web/src src
COPY web/public public
COPY web/tests/*.test.ts tests/
COPY web/tests/fixtures tests/fixtures
RUN npm run typecheck && npm test && npm run build

FROM python:3.13-slim-bookworm@sha256:1b8094cc701da0a33fd11d116719b6e109cb7f411396ded3e325c0a7af06669d AS python-base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python-base AS tests
RUN mkdir -p /app/dist/assets
COPY backend/requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt
COPY backend/ .
COPY web/tests/fixtures /fixtures

FROM python-base AS runtime
COPY backend/config config
COPY backend/reviews reviews
COPY backend/templates templates
COPY backend/manage.py scripts/entrypoint.sh ./
COPY --from=frontend /web/dist /app/dist
RUN python -c "import gzip, pathlib, re; entry = re.findall(r'src=\"(/assets/[^\"]+\.js)\"', pathlib.Path('dist/index.html').read_text()); sizes = [len(gzip.compress(pathlib.Path('dist' + p).read_bytes())) for p in entry]; print('Initial JS (gzip bytes):', sum(sizes)); assert 0 < sum(sizes) <= 200000"
USER 10001:10001
ENTRYPOINT ["./entrypoint.sh"]
