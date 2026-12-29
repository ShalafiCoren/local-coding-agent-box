#!/usr/bin/env python3
"""Copia las fotos de CARPETA a SALIDA con 1600 px de lado como mucho y la fecha de la foto delante del nombre.
Las originales solo se leen."""
import argparse, datetime, os, re, sys
from PIL import Image, ImageOps

LADO, TIPOS = 1600, ('.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.bmp', '.gif')


def fecha(im, ruta):
    e = im.getexif()
    for t in (e.get_ifd(0x8769).get(0x9003), e.get_ifd(0x8769).get(0x9004), e.get(0x0132)):
        m = re.match(r'(\d{4})[:-](\d\d)[:-](\d\d)', str(t or ''))
        if m and m[1] != '0000': return '-'.join(m.groups())
    return datetime.date.fromtimestamp(os.path.getmtime(ruta)).isoformat()


def main():
    a = argparse.ArgumentParser(description=__doc__); a.add_argument('carpeta'); a.add_argument('salida'); a.add_argument('--lado', type=int, default=LADO, help='pixeles del lado largo (1600)'); o = a.parse_args()
    ent, sal = os.path.abspath(o.carpeta), os.path.abspath(o.salida)
    if not os.path.isdir(ent): print('No existe la carpeta: %s' % ent, file=sys.stderr); return 2
    if sal == ent: print('La salida tiene que ser otra carpeta: las originales no se tocan.', file=sys.stderr); return 2
    n, malas, usados = 0, [], set()
    for d, ds, fs in os.walk(ent):
        ds[:] = sorted(x for x in ds if os.path.abspath(os.path.join(d, x)) != sal)
        for f in sorted(fs):
            p = os.path.join(d, f); b, ext = os.path.splitext(f)
            if ext.lower() not in TIPOS: continue
            try:
                with Image.open(p) as im:
                    im.load(); dia, fmt, exif = fecha(im, p), im.format, im.getexif(); im = ImageOps.exif_transpose(im); im.thumbnail((o.lado, o.lado), Image.LANCZOS); exif.pop(0x0112, None); exif[0x0112] = 1
                    base = '%s %s' % (dia, b); dst, i = base + ext.lower(), 2
                    while dst.lower() in usados: dst = '%s (%d)%s' % (base, i, ext.lower()); i += 1
                    usados.add(dst.lower()); os.makedirs(sal, exist_ok=True); k = {'quality': 88} if fmt in ('JPEG', 'WEBP') else {}
                    im.save(os.path.join(sal, dst), fmt, exif=exif, **k); n += 1
            except Exception as e: malas.append('%s: %s' % (os.path.relpath(p, ent), e))
    print('%d fotos en %s' % (n, sal) if n else 'No hay fotos en %s' % ent)
    for m in malas: print('  no he podido con %s' % m, file=sys.stderr)
    return 0


if __name__ == '__main__': sys.exit(main())
