# Imagen de la caja de agentes locales. La construye wslc:
#   wslc build -t agentes-locales:2 imagen          (desde la carpeta de la caja)
#
# Version 2. El agente no podia probar lo que hacia: sin pip, sin modulos, sin
# navegador y sin PowerShell. En cinco sesiones perdio 16 llamadas buscandolos, y lo que no
# pudo probar lo dio por bueno. Aqui van las herramientas con las que se comprueba un programa
# como lo usaria una persona. La version 1 llevaba solo Pi, Letta, ripgrep y fd.
#
# Versiones fijadas. --ignore-scripts: un paquete de npm no ejecuta
# nada al instalarse (lo recomienda Pi en su guia).
FROM node:24
RUN apt-get update && apt-get install -y --no-install-recommends \
      ripgrep fd-find python3-pip python3-venv jq sqlite3 shellcheck tree lsof psmisc \
      net-tools iproute2 zip unzip bsdextrautils ffmpeg imagemagick \
      fonts-dejavu fonts-noto-color-emoji \
 && ln -s /usr/bin/fdfind /usr/local/bin/fd && rm -rf /var/lib/apt/lists/*
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/navegador PIP_BREAK_SYSTEM_PACKAGES=1 PIP_ROOT_USER_ACTION=ignore
RUN pip install --no-cache-dir pytest pyyaml requests beautifulsoup4 lxml pillow openpyxl \
      flask ruff playwright==1.66.0 \
 && python3 -m playwright install --with-deps chromium && rm -rf /var/lib/apt/lists/*
# PowerShell 7: analiza y ejecuta .ps1. No es el 5.1 de Windows, pero caza la sintaxis.
RUN curl -fsSL -o /tmp/p.tgz https://github.com/PowerShell/PowerShell/releases/download/v7.7.1/powershell-7.7.1-linux-x64.tar.gz \
 && echo "a65a8c81e51dbc4d4f492c737b0a0c635444107748bfb470b04819932dde79eb  /tmp/p.tgz" | sha256sum -c - && mkdir -p /opt/pwsh && tar xzf /tmp/p.tgz -C /opt/pwsh \
 && chmod +x /opt/pwsh/pwsh && ln -s /opt/pwsh/pwsh /usr/local/bin/pwsh && rm /tmp/p.tgz
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 POWERSHELL_TELEMETRY_OPTOUT=1
RUN npm install -g --ignore-scripts @earendil-works/pi-coding-agent@1.9.1 \
      @letta-ai/letta-code@0.34.98 typescript@7.0.2 html-validate@11.28.0 \
 && npm cache clean --force
WORKDIR /work
