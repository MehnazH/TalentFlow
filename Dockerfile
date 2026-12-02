
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY . .

RUN mkdir -p uploads/resumes uploads/documents

EXPOSE 5000

CMD ["sh", "-c", "python -c 'from run import app, db; ctx = app.app_context(); ctx.push(); db.create_all(); ctx.pop()' && gunicorn --bind 0.0.0.0:5000 run:app"]
