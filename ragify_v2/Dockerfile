FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 RAGIFY_DATA_DIR=/data
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001 /data
COPY *.py ./ragify_v2/
COPY tests/*.py ./ragify_v2/tests/
USER 10001
CMD ["python","-m","uvicorn","ragify_v2.main:app","--host","0.0.0.0","--port","8001"]
