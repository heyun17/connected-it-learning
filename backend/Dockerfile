FROM python:3.13-slim

WORKDIR /workspace

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Prepare local webfont assets into the production image so runtime font loading
# never depends on a third-party CDN.
RUN python scripts/fetch_webfonts.py

CMD ["uvicorn", "server.main:api", "--host", "0.0.0.0", "--port", "8000"]
