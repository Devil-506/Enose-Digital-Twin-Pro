FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MODEL_DIR=/app/artifacts
COPY ml/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY ml ./ml
COPY common.py db.py train.py simulator.py analysis.py study_tools.py ./
COPY emulator ./emulator
COPY firmware/include/config.h ./firmware/include/config.h
RUN python -m ml.train_model --out /app/artifacts && useradd -r -u 10001 app
USER app
EXPOSE 8001
CMD ["sh","-c","uvicorn ml.app:app --host 0.0.0.0 --port ${PORT:-8001}"]
