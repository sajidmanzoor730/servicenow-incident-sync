FROM python:3.12-slim
WORKDIR /app
COPY sync.py .
RUN useradd --create-home --uid 10001 syncuser && mkdir /data && chown syncuser /data
USER syncuser
ENV SYNC_DB=/data/sync.db PYTHONUNBUFFERED=1 BIND_HOST=0.0.0.0
EXPOSE 8080
CMD ["python","sync.py"]
