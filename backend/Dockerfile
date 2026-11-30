# Backend del analizador: Flask + Python/PHP/Java + herramientas de analisis estatico.
# Docker solo empaqueta el BACKEND; la pagina web se publica aparte en GitHub Pages.
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    TOOLS_DIR=/opt/tools PATH=/opt/venv/bin:$PATH PORT=10000

RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-venv php-cli php-xml php-mbstring openjdk-21-jdk-headless \
      curl unzip ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# Herramientas con version fija (las mismas con las que se hicieron los experimentos)
WORKDIR /opt/tools
RUN curl -fsSL -o phpstan.phar https://github.com/phpstan/phpstan/releases/download/2.3.7/phpstan.phar \
 && curl -fsSL -o phpcs.phar https://github.com/PHPCSStandards/PHP_CodeSniffer/releases/download/4.0.4/phpcs.phar \
 && curl -fsSL -o checkstyle.jar https://github.com/checkstyle/checkstyle/releases/download/checkstyle-14.4.0/checkstyle-14.4.0-all.jar \
 && curl -fsSL -o pmd.zip "https://github.com/pmd/pmd/releases/download/pmd_releases%2F7.30.0/pmd-dist-7.30.0-bin.zip" \
 && unzip -q pmd.zip && rm pmd.zip \
 && curl -fsSL -o spotbugs.zip https://github.com/spotbugs/spotbugs/releases/download/4.10.5/spotbugs-4.10.5.zip \
 && unzip -q spotbugs.zip && rm spotbugs.zip

WORKDIR /app
COPY requirements.txt .
RUN python3 -m venv /opt/venv && pip install -r requirements.txt
COPY . .

# Usuario sin privilegios: el codigo analizado nunca se ejecuta, pero se aplica minimo privilegio
RUN useradd -m -u 10001 app && chown -R app /app
USER app

# Un solo worker (memoria limitada del plan gratuito); varios hilos esperan el turno de analisis
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 120 app:app"]
