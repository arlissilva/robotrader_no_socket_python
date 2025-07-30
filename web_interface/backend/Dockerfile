FROM python:3.10

WORKDIR /app

# Copia o requirements primeiro para cache otimizado
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copia o restante do código do backend
COPY . .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

