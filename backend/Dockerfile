FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    DJANGO_SETTINGS_MODULE=config.settings

WORKDIR /app

# Create non-root runtime user
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser

# Install Python dependencies
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source
COPY backend/ /app/
RUN sed -i 's/\r$//' /app/start.sh && chmod +x /app/start.sh

# Pre-train the compact scikit-learn ETA model artifact matching this runtime
RUN DATABASE_URL=sqlite:///:memory: \
    CHANNEL_LAYER_BACKEND=memory \
    DEBUG=True \
    python manage.py train_eta_model

RUN chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\", \"8000\")}/healthz/', timeout=3)"

CMD ["/app/start.sh"]
