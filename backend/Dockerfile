FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATA_DIR=/data
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY backend ./backend
COPY common.py db.py alerts.py digital_twin.py devicelink.py simulator.py ./
COPY emulator ./emulator
COPY firmware/include/config.h ./firmware/include/config.h
RUN mkdir /data && useradd -r -u 10001 app && chown app /data
USER app
EXPOSE 8000
CMD ["sh","-c","uvicorn backend.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
