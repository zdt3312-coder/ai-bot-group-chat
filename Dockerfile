FROM python:3.12-alpine
WORKDIR /app
COPY app ./app
COPY static ./static
COPY main.py ./
ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:8000/api/health || exit 1
CMD ["python3", "main.py"]
