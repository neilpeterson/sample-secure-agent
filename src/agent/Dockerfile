# Builds the agent's container. Foundry needs a linux/amd64 image.
FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py identity.py knowledge.py instructions.md ./

RUN useradd --create-home agent
USER agent

EXPOSE 8088
CMD ["python", "main.py"]
