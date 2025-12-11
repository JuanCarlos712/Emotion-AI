FROM python:3.9-slim

WORKDIR /app

# Instalar dependencias del sistema necesarias para OpenCV y otras librerías
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    ffmpeg \
    libgtk2.0-0 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements
COPY requirements.txt .

# Instalar dependencias de Python
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código de la aplicación
COPY . .

# Crear carpetas necesarias
RUN mkdir -p /tmp/uploads /tmp/processed

# Exponer puerto
ENV PORT=10000
EXPOSE $PORT

# Comando de inicio
CMD exec gunicorn --bind :$PORT --workers 1 --threads 8 --timeout 0 app:app