FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PORT=8000
# SITE_URL must be your real domain (e.g. https://hammil.com) so Google gets correct links
CMD python build.py && uvicorn app:app --host 0.0.0.0 --port ${PORT}
