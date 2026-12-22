FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY storage.py bot.py dashboard.py test_storage.py test_dashboard.py index.html app.js avatar.gif ./
RUN python -m unittest && DB_PATH=:memory: python -c "from bot import bot; assert len(bot.tree.get_commands()) == 16"
ENV DB_PATH=/data/lovespot.db
EXPOSE 8080
CMD ["python", "-u", "bot.py"]
