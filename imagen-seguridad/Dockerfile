# Imagen de los perfiles «ciber» y «reversing» de la caja de agentes. Parte de la general, que se
# construye antes:
#   wslc build -t agentes-seguridad:1 imagen-seguridad          (desde la carpeta de la caja)
# Versiones: las de Debian bookworm, y radare2 6.2.6 fijado (su .deb oficial).
FROM agentes-locales:2

# Binarios, firmware y red: lo que usan las plantillas de los dos perfiles.
RUN apt-get update && apt-get install -y --no-install-recommends \
    binutils file xxd binwalk gdb nmap netcat-openbsd dnsutils whois jq sqlite3 \
    python3-pip

# radare2: desensamblar, funciones, referencias cruzadas. El de Debian no esta en bookworm.
RUN curl -fsSL -o /opt/radare2_6.2.6_amd64.deb \
      https://github.com/radareorg/radare2/releases/download/6.2.6/radare2_6.2.6_amd64.deb \
 && apt-get install -y /opt/radare2_6.2.6_amd64.deb

# PE (Windows), ELF y desensamblado desde Python.
RUN pip3 install --break-system-packages pefile capstone lief pyelftools

WORKDIR /work
