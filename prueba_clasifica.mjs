// Prueba de queEs() de encargo.ts: ¿distingue una pregunta de un encargo, escritos como los escribe el usuario?
// Necesita el motor. Dentro de la caja: node /p/prueba_clasifica.mjs   (con MOTOR puesto)
import { queEs } from "/caja/extensiones/encargo.ts";
const CASOS = [
	["charla", "tienes acceso a internet?"], ["charla", "ok puedes mirar la hora que es?"], ["charla", "abre el informe que lo lea"],
	["charla", "puedes mirar en que esta el proyecto?"], ["charla", "que modelo eres"], ["charla", "como se usa lo que has hecho?"],
	["charla", "cuanto ocupa la carpeta?"], ["charla", "que has cambiado?"], ["charla", "gracias, esta muy bien"], ["charla", "que es un puerto?"],
	["charla", "funciona en el movil?"], ["charla", "donde se guardan los datos?"], ["charla", "hola que tal"], ["charla", "explicame que hace ese archivo"],
	["encargo", "ok haz un speedrun hasta las 8:00 utc, el trabajo es estudiar tus capacidades, hacer una lista de lo que puedes hacer, y buscar por internet ejemplos"],
	["encargo", "haz ese y testea que funcione 100%"], ["encargo", "quiero un acceso directo, que al pulsarlo se abra como un juego, con todo lo que necesite para funcionar"],
	["encargo", "si, pero no porque yo te lo diga, eso tiene que salir de ti, arreglalo y luego revisa que funcione"], ["encargo", "hazme un conversor de pdf a texto"],
	["encargo", "el boton de borrar no hace nada"], ["encargo", "ponlo en español"], ["encargo", "necesito algo para renombrar las fotos por fecha"],
	["encargo", "mejora el diseño que es feo"], ["encargo", "me gustaria tener una agenda de contactos"], ["encargo", "traduce el archivo notas.txt al ingles"],
	["encargo", "haz que el fondo sea negro"], ["encargo", "crea una web con el resumen de estos archivos"], ["encargo", "falla al guardar con tildes"],
	["encargo", "añade un buscador"], ["encargo", "sigue con lo de ayer hasta que funcione"],
];
let bien = 0; const t0 = Date.now();
for (const [debe, m] of CASOS) { const r = await queEs(m, ""); if (r === debe) bien++; else console.log(`  MAL  ${m}  -> ${r}, era ${debe}`); }
console.log(`${bien} de ${CASOS.length}, ${((Date.now() - t0) / CASOS.length / 1000).toFixed(1)} s cada uno`);
process.exit(bien === CASOS.length ? 0 : 1);
