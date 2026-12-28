FROM cloudflare/cloudflared:2026.12.2 AS cloudflared

FROM python:3.14-slim

COPY --from=cloudflared /usr/local/bin/cloudflared /usr/local/bin/cloudflared

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "main.py"]
