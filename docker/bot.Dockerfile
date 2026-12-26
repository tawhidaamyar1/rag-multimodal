FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir python-telegram-bot requests python-dotenv truststore
COPY app/bot.py app/bot.py
RUN useradd --create-home bot
USER bot
CMD ["python", "app/bot.py"]
