FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOST=0.0.0.0
WORKDIR /app
COPY pyproject.toml requirements.lock ./
COPY sniper ./sniper
RUN pip install --no-cache-dir -r requirements.lock . && useradd --uid 10001 --create-home sniper && mkdir data && chown -R sniper:sniper /app
COPY config.yaml ./
USER sniper
EXPOSE 8787
HEALTHCHECK --interval=60s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8787/health/live',timeout=3)"
CMD ["python", "-m", "sniper.cli", "serve"]

