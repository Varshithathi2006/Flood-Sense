FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 FLOODSENSE_CPU_THREADS=4
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements-research.txt .
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1 && pip install -r requirements-research.txt gunicorn
COPY research research
COPY models_benchmark models_benchmark
COPY damage_extraction damage_extraction
EXPOSE 5050
CMD ["gunicorn","--bind","0.0.0.0:5050","--workers","1","--timeout","300","research.server:app"]
