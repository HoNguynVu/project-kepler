FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt requirements-scraper.txt requirements-task2.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 kepler \
    && mkdir /app/data && chown kepler /app/data
COPY main.py ./
COPY config/ config/
COPY src/ src/
COPY tests/ tests/
COPY content/ content/
USER kepler
RUN python -m unittest discover -s tests -v
ENTRYPOINT ["python", "main.py"]
