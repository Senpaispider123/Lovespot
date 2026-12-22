FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY check_panel.py storage.py bot.py dashboard.py test_storage.py test_dashboard.py index.html app.js avatar.gif ./
RUN python -m unittest && python check_panel.py
ENV DB_PATH=/data/lovespot.db
EXPOSE 8080
CMD ["python", "-u", "bot.py"]
