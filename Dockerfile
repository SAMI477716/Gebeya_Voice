FROM python:3.12-slim

ARG INSTALL_ASR=0
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

COPY requirements-bot.txt requirements-asr.txt ./
RUN pip install -r requirements-bot.txt && \
    if [ "$INSTALL_ASR" = "1" ]; then \
      pip install -r requirements-asr.txt --extra-index-url https://download.pytorch.org/whl/cpu; \
    fi

COPY . .
CMD ["python", "-m", "bot"]
