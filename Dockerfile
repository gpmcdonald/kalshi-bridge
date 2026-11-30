FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY demo_container.py server.py providers.py predictions.py public_catalog.py public_socket.py ./
USER 10001:10001
EXPOSE 8787
CMD ["python", "-m", "uvicorn", "demo_container:create_demo_app", "--factory", "--host", "0.0.0.0", "--port", "8787", "--no-access-log"]
