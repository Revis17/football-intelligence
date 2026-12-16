# Football Intelligence — premium web app container
# Build:  docker build -t football-intelligence .
# Run:    docker run -p 8600:8600 football-intelligence
# Optional one-time data import inside the container:
#   docker exec <container> python scripts/import_openfootball.py
#   docker exec <container> python scripts/sync_espn.py
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PORT=8600
EXPOSE 8600

# ${PORT} lets Render/Railway/Fly inject their port; default 8600 locally.
CMD ["sh", "-c", "uvicorn api_server:app --host 0.0.0.0 --port ${PORT:-8600}"]
