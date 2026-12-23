FROM node:20-slim AS appli
WORKDIR /appli
COPY appli/package*.json ./
RUN npm ci
COPY appli .
RUN npm run build

# Debian 13 : assez récent pour les moteurs téléchargés par l'Atelier
FROM python:3.13-slim-trixie
# mesa : cartes AMD et Intel. NVIDIA apporte son propre pilote (nvidia-container-toolkit).
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libvulkan1 mesa-vulkan-drivers libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /atelier
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY atelier.py moteurs.py ./
COPY base base
COPY conteur conteur
COPY images images
COPY --from=appli /appli/dist appli/dist
ENV ATELIER_ADRESSE=0.0.0.0 ATELIER_DONNEES=/donnees PYTHONUNBUFFERED=1
VOLUME /donnees
EXPOSE 8100
HEALTHCHECK --start-period=120s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/api/atelier/etat', timeout=5)"
STOPSIGNAL SIGTERM
CMD ["python", "atelier.py", "--sans-navigateur"]
