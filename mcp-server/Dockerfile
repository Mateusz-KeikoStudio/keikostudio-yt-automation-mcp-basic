FROM python:3.10-slim
WORKDIR /app
COPY app.py /app
RUN pip install mcp starlette uvicorn
EXPOSE 3001
CMD ["python", "app.py"]

