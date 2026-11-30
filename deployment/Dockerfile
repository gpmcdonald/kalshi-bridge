FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements/requirements.txt requirements/requirements.txt
RUN python -m pip install --no-cache-dir -r requirements/requirements.txt
COPY bridge/ bridge/
COPY deployment/__init__.py deployment/demo_container.py deployment/
USER 10001:10001
EXPOSE 8787
CMD ["python", "-m", "uvicorn", "deployment.demo_container:create_demo_app", "--factory", "--host", "0.0.0.0", "--port", "8787", "--no-access-log"]
