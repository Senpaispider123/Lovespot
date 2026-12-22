FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY storage.py bot.py test_storage.py ./
RUN python -m unittest && DB_PATH=:memory: python -c "from bot import bot; assert len(bot.tree.get_commands()) == 15"
ENV DB_PATH=/data/lovespot.db
COPY avatar.gif apply_avatar.py ./
CMD ["python", "-u", "apply_avatar.py"]
