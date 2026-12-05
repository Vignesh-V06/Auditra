FROM python:3.12.16-slim-bookworm
WORKDIR /app
COPY src/ /app/src/
COPY examples/ /app/examples/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
RUN mkdir -p /app/reports
CMD ["python", "-m", "auditra", "--input", "examples/sample_calls.json", "--output", "reports/audit.json"]
