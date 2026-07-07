FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/
COPY server.py .

RUN mkdir -p /app/logs

ENV SJ_SIMULATION=true
ENV MCP_HOST=0.0.0.0
ENV MCP_PORT=9090
ENV LOG_DIR=/app/logs

EXPOSE 9090

CMD ["python", "server.py"]
