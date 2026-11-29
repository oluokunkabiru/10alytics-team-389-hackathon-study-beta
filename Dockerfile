# StudyBeta dashboard. Build: docker build -t studybeta .
# Run:   docker run -p 8501:8501 --env-file .env studybeta
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --timeout 120 --retries 10 -r requirements.txt

COPY pyproject.toml ./
COPY src/ src/
COPY dashboard/ dashboard/
COPY schema/ schema/
COPY curriculum/ curriculum/
COPY content/ content/
COPY models/ models/
COPY .streamlit/ .streamlit/

# Build the seeded synthetic sample into the image so the dashboard opens
# instantly. The committed models score it; nothing is retrained.
RUN python -m src.synthetic.generate --students 2000 --seed 42 --out data/synthetic/attempts.csv \
 && python -m src.pipeline.run --input data/synthetic/attempts.csv --out data/processed/ \
 && python -m src.models.score --data data/processed/

RUN useradd --create-home studybeta && chown -R studybeta /app
USER studybeta

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"
CMD ["streamlit", "run", "dashboard/app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
