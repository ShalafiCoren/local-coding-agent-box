## Cómo se escribe un guion (`ensaya`, `prueba`, `fallo`)

Es Python normal. Corre en una copia limpia del proyecto, también si escribes `/work`. No importes nada, ya lo tienes. `prueba` y `fallo` corren siempre desde cero: todo lo que el guion necesita lo crea él mismo, en `/tmp`. Lo que hayas creado antes con bash no está:

```
corre('python3 x.py datos --opcion')   # .codigo  .out  .err  .texto
arranca()                              # solo si es un servidor: lo arranca y espera a que conteste
arranca(desde='/tmp/otra')             # lo mismo, lanzado desde otra carpeta
reinicia()                             # lo cierra y lo abre otra vez;  reinicia(True) = corte de luz
p = abre('/')                          # la página en un navegador;  abre('juego.html') si no hay servidor
p = abre('/', movil=True)              # móvil de 390x800 con pantalla táctil
cumple(condicion, 'qué está mal')      # si es falso, el guion acaba en «no cumple»
igual(a, b, 'qué se compara')
```

Con la página:

```
p.escribe('Importe', '12,50')     p.pulsa('Guardar')      p.pulsa_en('Cena', 'Borrar')
p.ve('texto')  p.no_ve('texto')   p.texto()               p.elementos()
p.tecla('ArrowLeft', mantiene=500)   p.tecla('Shift+Tab')   p.arrastra(60,600, 300,600)   p.toca(200,400)
p.lleva('Comprar pan', 'miércoles')   # arrastra: lo coge por su texto y lo suelta donde pone lo otro
p.recarga()   p.espera(800)       p.cambia(1000)          p.descarga('Descargar')   # ruta del fichero
p.js('()=>localStorage.length')   p.errores()             p.desborda()              # px que se sale
p.defectos()                      # lista: letra que no se lee, botones tapados, imágenes deformadas, lo que se sale
p.captura('nombre')               p.avisos                # textos de los alert y confirm (se aceptan solos)
```

Los campos, los botones y lo que se arrastra se buscan por lo que se lee: su etiqueta, su texto o su título. Si no encuentra uno, el error te dice los que hay. No vayas a buscar clases o identificadores al código para pulsar o arrastrar: eso no lo hace nadie al usarlo. Usa `p.espera(ms)`, nunca `time.sleep`.

Ejemplo de un programa con página, y de uno de consola:

```
arranca(); p = abre('/')
p.escribe('Nombre', 'Peñíscola'); p.pulsa('Añadir')
cumple(p.ve('Peñíscola'), 'no sale en la lista al añadirlo')
reinicia(); p = abre('/')
cumple(p.ve('Peñíscola'), 'se pierde al cerrar el programa')
```

```
corre('rm -rf /tmp/c; mkdir -p /tmp/c/sub; echo hola > /tmp/c/a.txt; echo hola > "/tmp/c/sub/niña.txt"')
s = corre('python3 ordena.py /tmp/c --mover')
igual(s.codigo, 0, 'sale con error: ' + s.err)
cumple(os.path.exists('/tmp/c/a.txt'), 'se ha llevado el original')
```
