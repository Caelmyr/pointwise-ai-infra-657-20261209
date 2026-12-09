FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /bench
COPY commutator/ ./commutator/
COPY tests/ ./tests/
COPY sample_data/ ./sample_data/
CMD ["python", "-m", "commutator"]
