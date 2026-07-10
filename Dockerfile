# Image de base legere : le projet est du Python pur (aucune dependance systeme
# compilee requise par Pillow pour du simple PNG, les wheels manylinux suffisent).
FROM python:3.12-slim

WORKDIR /app

# Couche dependances separee du code : evite de reinstaller les paquets a chaque
# modification du code source (cache Docker par couche).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

CMD ["python", "app.py"]
