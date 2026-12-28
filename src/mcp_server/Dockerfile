# Builds the MCP server's container.
FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY queries ./queries

RUN useradd --create-home server
USER server

EXPOSE 8080
CMD ["python", "main.py"]
