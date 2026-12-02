# The recipe for packaging the API so it runs the same on any machine.
FROM python:3.12-slim

# Don't write .pyc files; show logs immediately.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Install packages first: Docker caches this step, so rebuilds are fast when only code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Run as a normal user, not root (safer if the app is ever compromised).
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
# Apply database migrations, then start the server.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
