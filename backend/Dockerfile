FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive

# Install LibreOffice Writer (headless .odt/.pdf export), Graphviz (300 DPI diagrams), and Traditional Chinese Kai + Noto fonts
RUN apt-get update && apt-get install -y --no-install-recommends \
    libreoffice-writer \
    graphviz \
    fonts-arphic-ukai \
    fonts-noto-cjk \
    && printf '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n  <alias>\n    <family>標楷體</family>\n    <prefer><family>AR PL UKai TW</family><family>Noto Serif CJK TC</family><family>Noto Sans CJK TC</family></prefer>\n  </alias>\n  <alias>\n    <family>DFKai-SB</family>\n    <prefer><family>AR PL UKai TW</family><family>Noto Serif CJK TC</family><family>Noto Sans CJK TC</family></prefer>\n  </alias>\n  <alias>\n    <family>BiauKai</family>\n    <prefer><family>AR PL UKai TW</family><family>Noto Serif CJK TC</family><family>Noto Sans CJK TC</family></prefer>\n  </alias>\n</fontconfig>\n' > /etc/fonts/local.conf \
    && fc-cache -fv \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Pre-build docxtpl master template and create runtime storage dirs
RUN python -m app.modules.plan_generator.template_builder && mkdir -p /app/exports /app/data

EXPOSE 8000

# Respect Render's dynamic $PORT environment variable (defaults to 8000 locally)
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
