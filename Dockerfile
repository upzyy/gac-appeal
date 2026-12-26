FROM python:3.12-slim
WORKDIR /app
COPY bot.py draft.py portal.py bridge.py ./
ENV DATA_DIR=/data
CMD ["python","-u","bot.py"]
