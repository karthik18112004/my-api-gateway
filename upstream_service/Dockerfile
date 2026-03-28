FROM python:3.11-slim

WORKDIR /app

RUN pip install flask gunicorn

COPY app.py .

EXPOSE 5001

CMD ["gunicorn", "--bind", "0.0.0.0:5001", "--workers", "2", "app:app"]
