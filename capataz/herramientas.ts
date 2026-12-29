/**
 * Las herramientas y los frenos de cada sesion que lanza el capataz.
 *
 * HERRAMIENTAS. Todas ejecutan algo de verdad y devuelven lo que paso:
 *   ensaya     un guion de Python que usa el programa como una persona (ensayo.py)
 *   prueba     lo mismo, y queda como prueba fija de un criterio
 *   fallo      lo mismo, pero el guion tiene que FALLAR: sin eso, el fallo no se apunta
 *   imposible  un criterio que no se puede comprobar usando el programa; sale en el parte
 *   servicio   arranca, para o mira un programa que se queda en marcha
 *   busca      busca en internet;  lee_web  baja una pagina y la deja en texto
 *   plan, objecion, dictamen, leccion   la entrega de cada papel, con su forma comprobada
 *
 * FRENOS. Cada uno viene de algo que paso en las primeras sesiones del agente:
 *   - 19 «pkill python3», y 11 mataron a la propia orden que los lanzaba (codigo 137);
 *   - una orden sin limite de tiempo dejo la sesion colgada hasta que el usuario la cerro;
 *   - la misma llamada que ya habia fallado, repetida 11 veces;
 *   - un .ps1 reescrito con los mismos errores: ahora la sintaxis se dice al guardar;
 *   - terminar sin entregar lo del papel: aqui no se puede (agent_before_settle);
 *   - los bucles: una vez repitio 30 veces la misma orden, que SALIA BIEN, y habria seguido una
 *     hora. Si entre medias no cambia ningun fichero, la tercera no se ejecuta; a la sexta se corta
 *     la sesion y sigue el capataz. Lo mismo si repite sin parar el mismo trozo de texto.
 *
 * El papel viene en CAPATAZ_PAPEL y lo que entrega va a CAPATAZ_SALIDA, una linea JSON cada
 * cosa. Quien decide es capataz.py; esto solo ejecuta, apunta y frena.
 */

import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import * as path from "node:path";
import { Type } from "typebox";

const PAPEL = process.env.CAPATAZ_PAPEL ?? "constructor";
const MIO = process.env.CAPATAZ_TMP ?? "/var/capataz";        // /tmp es del agente: lo limpia cuando quiere
mkdirSync(MIO, { recursive: true });
const SALIDA = process.env.CAPATAZ_SALIDA ?? `${MIO}/salida.jsonl`;
const AQUI = process.env.CAPATAZ_CASA ?? "/caja/capataz";
const ENCARGO = process.env.CAPATAZ_ENCARGO ?? "/encargo";
const PENDIENTES: string[] = JSON.parse(process.env.CAPATAZ_CRITERIOS ?? "[]");
const DEL_PEDIDO: string[] = JSON.parse(process.env.CAPATAZ_DEL_PEDIDO ?? "[]");
const PARTES = (process.env.CAPATAZ_PARTES ?? "").split(",").filter(Boolean);
const LIMITE_BASH = 120;

type Texto = { type: "text"; text: string } | { type: "image"; data: string; mimeType: string };
const texto = (t: string): Texto => ({ type: "text", text: t });
const apunta = (o: object) => appendFileSync(SALIDA, JSON.stringify(o) + "\n");
const cola = (t: string, n: number) => (t.length > n ? "…" + t.slice(-n) : t);

export default function (pi: ExtensionAPI) {
	let n = 0;
	const entregado = new Set<string>();
	const intentos = new Map<string, number>();
	let fallidas = new Map<string, { n: number; t: number }>();
	let hechas = new Map<string, { n: number; t: number }>();   // llamadas iguales desde el ultimo cambio
	let seguidas = 0;                           // frenadas seguidas por repetir
	let escrito = "";                           // lo ultimo que va escribiendo, para ver si se atasca
	let avisosFin = 0;

	/** Corre un guion de ensayo. Devuelve codigo, texto y las capturas que haya hecho. */
	async function corre(guion: string, signal?: AbortSignal, fijo = false) {
		n += 1;
		const f = `${MIO}/guion-${process.pid}-${n}.py`;
		writeFileSync(f, guion.replace(/^```(?:python)?\s*\n/, "").replace(/\n```\s*$/, "\n"));
		const marca = `${process.pid}-${n}-${Date.now()}`;
		const r = await pi.exec("env", [`CAPATAZ_PRUEBA=${marca}`, "timeout", "-k", "5", "600", "python3", `${AQUI}/ensayo.py`, ...(fijo ? ["--fijo"] : []), f], { signal, timeout: 620000 });      // hasta 290 s esperando turno, y 300 el guion
		// Colgado o no, lo que arranco el guion no sigue: su servidor en el puerto tumbaba los guiones de detras.
		await pi.exec("python3", [`${AQUI}/mata_prueba.py`, marca], { timeout: 20000 });
		const t = (r.stdout + (r.stderr ? "\n" + r.stderr : "")).trim();
		const imgs = [...t.matchAll(/^CAPTURA: (.+)$/gm)].map((m) => m[1]).filter((p) => existsSync(p)).slice(-2);
		const codigo = r.killed || r.code === 124 ? 124 : r.code;
		return { codigo, t: codigo === 124 ? "El guion no ha terminado a tiempo.\n" + cola(t, 1500) : cola(t, 5000), imgs };
	}
	const conFotos = (t: string, imgs: string[]): Texto[] => [
		texto(t),
		...imgs.map((p) => ({ type: "image" as const, data: readFileSync(p).toString("base64"), mimeType: "image/png" })),
	];
	const GUION = Type.String({
		description: "Python. Ya tienes a mano: corre(orden), arranca(), reinicia(), abre(ruta), cumple(condicion, motivo), igual(a, b). " +
			"No hace falta importar nada. Corre en una copia limpia del proyecto.",
	});

	const TODAS: Record<string, () => void> = {
		ensaya: () => pi.registerTool({
			name: "ensaya", label: "Ensaya", executionMode: "sequential",
			description: "Usa el programa como una persona, en una copia limpia: lo arranca, abre la pagina en un navegador, escribe, pulsa, " +
				"mira lo que se ve. Devuelve lo que imprime el guion, los errores y las capturas (p.captura('nombre')).",
			parameters: Type.Object({ guion: GUION }),
			async execute(_id, p, signal) {
				const r = await corre(p.guion, signal);
				return { content: conFotos(`codigo ${r.codigo}\n${r.t}`, r.imgs), details: undefined, isError: r.codigo !== 0 };
			},
		}),
		prueba: () => pi.registerTool({
			name: "prueba", label: "Prueba", executionMode: "sequential",
			description: "Deja una prueba fija de un criterio. El guion se ejecuta ahora y tambien despues de cada arreglo. Tiene que salir " +
				"con cumple() solo si el criterio se cumple de verdad, usando el programa, no mirando su codigo.",
			parameters: Type.Object({
				criterio: Type.String({ description: "El id del criterio, por ejemplo C3" }),
				guion: GUION,
			}),
			async execute(_id, p, signal) {
				intentos.set(p.criterio, (intentos.get(p.criterio) ?? 0) + 1);
				const r = await corre(p.guion, signal, true);
				if (r.codigo === 3 || r.codigo === 124) {
					return { content: conFotos(`No la apunto: falla el guion, no el programa. Corrigelo y vuelve a llamar. Corre sin nada heredado: los ficheros que necesite los crea el propio guion, no bash.\n${r.t}`, r.imgs), details: undefined, isError: true };
				}
				entregado.add(p.criterio);
				apunta({ tipo: "prueba", criterio: p.criterio, guion: p.guion, codigo: r.codigo, salida: cola(r.t, 1500) });
				const faltan = PENDIENTES.filter((c) => !entregado.has(c));
				return {
					content: conFotos(`Apuntada la prueba de ${p.criterio}: ${r.codigo === 0 ? "CUMPLE" : "NO CUMPLE"}\n${r.t}\n` +
						(faltan.length ? `Faltan: ${faltan.join(", ")}` : "Ya estan todos los criterios."), r.imgs),
					details: undefined,
				};
			},
		}),
		imposible: () => pi.registerTool({
			name: "imposible", label: "Imposible",
			description: "Un criterio que no se puede comprobar usando el programa (por ejemplo, porque pide que algo cambie justo a mitad de una operacion). " +
				"Antes hay que intentarlo con `prueba`. Queda escrito en el parte del usuario como «sin comprobar». Los criterios que pide el no valen aqui.",
			parameters: Type.Object({ criterio: Type.String(), porque: Type.String({ description: "Que hace falta para comprobarlo y por que aqui no se puede" }) }),
			async execute(_id, p) {
				const malo = DEL_PEDIDO.includes(p.criterio) ? `${p.criterio} lo pide el usuario: hay que comprobarlo. Busca otra forma.`
					: (intentos.get(p.criterio) ?? 0) < 2 ? `Intentalo antes: llevas ${intentos.get(p.criterio) ?? 0} pruebas de ${p.criterio}.` : "";
				if (malo) return { content: [texto(malo)], details: undefined, isError: true };
				entregado.add(p.criterio);
				apunta({ tipo: "imposible", criterio: p.criterio, porque: p.porque });
				const faltan = PENDIENTES.filter((c) => !entregado.has(c));
				return { content: [texto(`Apuntado. ${faltan.length ? "Faltan: " + faltan.join(", ") : "Ya estan todos."}`)], details: undefined };
			},
		}),
		fallo: () => pi.registerTool({
			name: "fallo", label: "Fallo", executionMode: "sequential",
			description: "Apunta un fallo del programa. El guion tiene que demostrarlo: ahora debe NO cumplirse, y cumplirse cuando este arreglado. " +
				"Si el guion sale bien, no hay fallo y no se apunta.",
			parameters: Type.Object({
				titulo: Type.String({ description: "Que le pasa a quien usa el programa, en una frase" }),
				gravedad: Type.Union([Type.Literal("grave"), Type.Literal("leve")], {
					description: "grave: no hace lo pedido, pierde datos, se rompe o engaña. leve: molesta, pero se puede usar",
				}),
				guion: GUION,
			}),
			async execute(_id, p, signal) {
				const r = await corre(p.guion, signal, true);
				if (r.codigo === 0) {
					return { content: conFotos("No lo apunto: tu guion se cumple, asi que no demuestra ningun fallo. Busca otro.\n" + r.t, r.imgs), details: undefined, isError: true };
				}
				if (r.codigo !== 1) {
					return { content: conFotos("No lo apunto: falla tu guion, no el programa. Corrigelo.\n" + r.t, r.imgs), details: undefined, isError: true };
				}
				apunta({ tipo: "fallo", titulo: p.titulo, gravedad: p.gravedad, guion: p.guion, salida: cola(r.t, 1500) });
				return { content: conFotos(`Apuntado (${p.gravedad}): ${p.titulo}\n${r.t}\nSigue buscando otros distintos.`, r.imgs), details: undefined };
			},
		}),
		servicio: () => pi.registerTool({
			name: "servicio", label: "Servicio", executionMode: "sequential",
			description: "Para programas que se quedan en marcha (un servidor). arranca: lo lanza aparte y espera a que conteste en su puerto. " +
				"para: lo para. log: lo ultimo que ha escrito. No uses bash con & ni pkill para esto.",
			parameters: Type.Object({
				accion: Type.Union([Type.Literal("arranca"), Type.Literal("para"), Type.Literal("log")]),
				orden: Type.Optional(Type.String({ description: "Solo para arranca. Ejemplo: python3 app.py" })),
				puerto: Type.Optional(Type.Number()),
			}),
			async execute(_id, p, signal) {
				const r = await pi.exec("python3", [`${AQUI}/servicio.py`, p.accion, p.orden ?? "", String(p.puerto ?? 0)], { signal, timeout: 60000 });
				return { content: [texto(cola((r.stdout + r.stderr).trim(), 3000) || "hecho")], details: undefined, isError: r.code !== 0 };
			},
		}),
		calcula: () => pi.registerTool({
			name: "calcula", label: "Calcula",
			description: "Hace una cuenta y devuelve el resultado, para no hacerla de cabeza. Como en Python: (100 - 32) * 5 / 9, round(36.6 * 9 / 5 + 32, 3), sum([87.40, 62.90]).",
			parameters: Type.Object({ cuenta: Type.String() }),
			async execute(_id, p, signal) {
				const r = await pi.exec("python3", [`${AQUI}/calcula.py`, p.cuenta], { signal, timeout: 15000 });
				return { content: [texto((r.stdout + r.stderr).trim().slice(0, 2000) || "sin resultado")], details: undefined, isError: r.code !== 0 };
			},
		}),
		busca: () => pi.registerTool({
			name: "busca", label: "Busca",
			description: "Busca en internet y devuelve titulos, direcciones y resumenes. Despues lee las buenas con lee_web.",
			parameters: Type.Object({ texto: Type.String() }),
			async execute(_id, p, signal) {
				const r = await pi.exec("python3", [`${AQUI}/red.py`, "busca", p.texto], { signal, timeout: 60000 });
				return { content: [texto(cola((r.stdout + r.stderr).trim(), 6000))], details: undefined, isError: r.code !== 0 };
			},
		}),
		lee_web: () => pi.registerTool({
			name: "lee_web", label: "Lee web",
			description: "Baja una pagina de internet y la devuelve como texto, sin menus ni codigo.",
			parameters: Type.Object({ url: Type.String(), desde: Type.Optional(Type.Number({ description: "Caracter por el que empezar, si es larga" })) }),
			async execute(_id, p, signal) {
				const r = await pi.exec("python3", [`${AQUI}/red.py`, "lee", p.url, String(p.desde ?? 0)], { signal, timeout: 60000 });
				return { content: [texto((r.stdout + r.stderr).trim().slice(0, 14000))], details: undefined, isError: r.code !== 0 };
			},
		}),
		plan: () => pi.registerTool({
			name: "plan", label: "Plan",
			description: "Entrega el plan. Se llama una sola vez, cuando lo tengas pensado entero.",
			parameters: Type.Object({
				titulo: Type.String({ description: "Nombre corto del programa, para el icono" }),
				resumen: Type.String({ description: "Que va a tener el usuario cuando este hecho, en dos o tres frases" }),
				entregable: Type.Object({
					tipo: Type.Union(["web", "html", "ordenes", "biblioteca", "documento", "datos", "otro"].map((x) => Type.Literal(x)), {
						description: "web: servidor con pagina. html: paginas sueltas sin servidor. ordenes: programa de consola",
					}),
					principal: Type.String({ description: "El fichero con el que se usa, con su ruta desde la carpeta. Ejemplo: app.py o juego.html" }),
					arranque: Type.String({ description: "La orden que lo arranca o lo usa. Vacio si es un html o un documento" }),
					puerto: Type.Number({ description: "El puerto si es web; 0 si no" }),
				}),
				criterios: Type.Array(Type.Object({
					que: Type.String({ description: "Algo que una persona puede comprobar usando el programa, con sus numeros si los hay" }),
					origen: Type.Union([Type.Literal("pedido"), Type.Literal("oficio")], {
						description: "pedido: lo dice el usuario. oficio: no lo dice, pero un profesional no lo entregaria sin eso",
					}),
				}), { minItems: 1, maxItems: 26 }),
				tamano: Type.Optional(Type.Union([Type.Literal("retoque"), Type.Literal("programa")], {
					description: "retoque: un cambio pequeño en un programa que ya esta entregado. programa: todo lo demas",
				})),
				pasos: Type.Array(Type.String(), { description: "En que orden se construye. Ficheros, estructura y decisiones", minItems: 2 }),
				cuidado: Type.Array(Type.String(), { description: "Lo que es facil hacer mal en este encargo" }),
				tiempo: Type.Optional(Type.String({
					description: "Solo si el usuario dice hasta que hora o cuanto tiempo hay que TRABAJAR en esto: copialo tal cual («hasta las 8:00 utc»). " +
						"Vacio si no lo dice, o si esa hora es parte del programa.",
				})),
			}),
			async execute(_id, p) {
				if (p.tamano !== "retoque" && p.criterios.length < 4) {
					return { content: [texto(`Un plan con ${p.criterios.length} criterios deja casi todo sin comprobar. Saca del pedido y del analisis al menos 4, y vuelve a llamar.`)], details: undefined, isError: true };
				}
				entregado.add("plan");
				apunta({ tipo: "plan", ...p });
				return { content: [texto(`Plan entregado con ${p.criterios.length} criterios.`)], details: undefined, terminate: true };
			},
		}),
		objecion: () => pi.registerTool({
			name: "objecion", label: "Objecion",
			description: "Entrega la correccion del plan. Con las tres listas vacias dices que el plan cumple el pedido entero.",
			parameters: Type.Object({
				anade: Type.Array(Type.Object({
					que: Type.String({ description: "El criterio que falta: que se hace, con que datos, que tiene que pasar" }),
					porque: Type.String({ description: "El trozo del pedido o el caso del analisis que se quedaba fuera" }),
				}), { maxItems: 10 }),
				cambia: Type.Array(Type.Object({
					id: Type.String({ description: "Por ejemplo C5" }),
					que: Type.String({ description: "El criterio entero, reescrito tal como queda: que se hace, con que datos y que tiene que pasar. No una instruccion ni una explicacion del cambio" }),
				}), { maxItems: 10 }),
				quita: Type.Array(Type.String({ description: "El id de un criterio que sobra, se repite o le haria daño al usuario" }), { maxItems: 8 }),
			}),
			async execute(_id, p) {
				entregado.add("objecion");
				apunta({ tipo: "objecion", ...p });
				return { content: [texto("Entregado.")], details: undefined, terminate: true };
			},
		}),
		dictamen: () => pi.registerTool({
			name: "dictamen", label: "Dictamen", executionMode: "sequential",
			description: "Decide quien tiene razon. Si la prueba esta mal, entrega el guion corregido: tiene que comprobar lo mismo de verdad.",
			parameters: Type.Object({
				culpable: Type.Union([Type.Literal("programa"), Type.Literal("prueba")]),
				porque: Type.String({ description: "Lo que has visto al ejecutarlo, no lo que supones" }),
				pista: Type.String({ description: "Si falla el programa: la causa y como arreglarla. Si falla la prueba: vacio" }),
				guion: Type.Optional(GUION),
			}),
			async execute(_id, p, signal) {
				let cod = -1;
				let t = "";
				if (p.culpable === "prueba") {
					if (!p.guion) return { content: [texto("Si la prueba esta mal, tienes que entregar el guion corregido.")], details: undefined, isError: true };
					const r = await corre(p.guion, signal, true);
					cod = r.codigo;
					t = r.t;
					if (cod === 3 || cod === 124) return { content: [texto("Tu guion corregido falla por si mismo:\n" + t)], details: undefined, isError: true };
				}
				entregado.add("dictamen");
				apunta({ tipo: "dictamen", ...p, codigo: cod, salida: cola(t, 1200) });
				return { content: [texto("Entregado. " + t)], details: undefined, terminate: true };
			},
		}),
		leccion: () => pi.registerTool({
			name: "leccion", label: "Leccion",
			description: "Entrega las lecciones de este encargo que valen para OTROS encargos. Lista vacia si no hay ninguna nueva.",
			parameters: Type.Object({
				lecciones: Type.Array(Type.String({ description: "Una frase: que hacer, y que pasa si no. Sin nombrar este proyecto" }), { maxItems: 3 }),
			}),
			async execute(_id, p) {
				entregado.add("leccion");
				apunta({ tipo: "leccion", lecciones: p.lecciones });
				return { content: [texto("Entregado.")], details: undefined, terminate: true };
			},
		}),
	};
	for (const h of (process.env.CAPATAZ_HERRAMIENTAS ?? "ensaya,servicio,busca,lee_web").split(",")) TODAS[h.trim()]?.();

	// ---------------------------------------------------------------- frenos
	/** ¿Ha cambiado algun fichero de codigo desde entonces? Los cambios hechos con bash tambien cuentan. */
	async function cambiado(t: number) {
		const r = await pi.exec("find", ["/work", "(", "-name", "node_modules", "-o", "-name", ".git", "-o", "-name", ".py", ")", "-prune", "-o", "-type", "f",
			"-regex", ".*\\.\\(py\\|js\\|mjs\\|ts\\|html\\|css\\|sh\\|ps1\\|sql\\|c\\|h\\|go\\|rs\\|md\\)", "-newermt", "@" + (t / 1000).toFixed(1), "-print", "-quit"], { timeout: 20000 });
		return r.stdout.trim() !== "";
	}
	const corta = (porque: string, ctx: { abort(): void }) => {
		apunta({ tipo: "bucle", porque });
		ctx.abort();
	};
	pi.on("tool_call", async (event, ctx) => {
		const i = event.input as { command?: string; timeout?: number; path?: string };
		if (event.toolName === "bash" && typeof i.command === "string") {
			const c = i.command;
			if (/\b(pkill|killall)\b[^|;&\n]*\b(python3?|node|bash|sh|pi)\b/.test(c) || /\bkill\s+(-9\s+)?-1\b/.test(c)) {
				return { block: true, reason: "Esa orden mata tambien al que la lanza y a tus propias herramientas. Para un servidor usa la herramienta «servicio» con accion «para»; para un puerto ocupado, «fuser -k 8000/tcp»." };
			}
			if (/(>|\btee\b|\brm\b|\bmv\b|\bcp\b|\bsed\s+-i)[^\n]*(?<![\w.\/-])\/(encargo|caja|agente|sesiones|lecciones|var\/capataz)\//.test(c)) {
				return { block: true, reason: "Esas carpetas son del capataz: guardan el pedido y las pruebas, y no se cambian. Trabaja en /work." };
			}
			if (!i.timeout) i.timeout = LIMITE_BASH;
			i.timeout = Math.min(i.timeout, 900);
		}
		if ((event.toolName === "write" || event.toolName === "edit") && typeof i.path === "string") {
			const a = path.resolve(process.cwd(), i.path);
			if (!a.startsWith("/work/") && !a.startsWith("/tmp/")) {
				return { block: true, reason: `No se escribe en ${a}. Tu carpeta es /work.` };
			}
			if (PARTES.includes(path.relative("/work", a))) {
				return { block: true, reason: `${path.basename(a)} lo escribe el capataz con lo que se mida al usar el programa. Lo que quieras contar, en tu respuesta final.` };
			}
		}
		const k = event.toolName + JSON.stringify(event.input);
		const mal = fallidas.get(k);
		if (mal && mal.n >= 2 && await cambiado(mal.t)) fallidas.delete(k);      // entre medias lo ha arreglado: que lo compruebe
		else if (mal && mal.n >= 2) {
			return { block: true, reason: "Esta misma llamada ya ha fallado dos veces igual. Repetirla no va a cambiar nada: lee el error, busca la causa y prueba otro camino." };
		}
		const antes = hechas.get(k);
		let veces = antes?.n ?? 0;
		if (antes && veces >= 2 && await cambiado(antes.t)) veces = 0;       // lo cambio con bash: vale repetir
		hechas.set(k, { n: veces + 1, t: Date.now() });
		if (veces >= 2) {
			seguidas += 1;
			if (seguidas >= 4) corta(`repite ${event.toolName} sin cambiar nada`, ctx);
			return { block: true, reason: `Ya has hecho esta misma llamada ${veces} veces y no ha cambiado ningun fichero: va a salir lo mismo. No la repitas. ` +
				"Si lo que salio esta mal, cambia el programa. Si esta bien, pasa a lo siguiente. Si ya no queda nada, termina con tu resumen." };
		}
		seguidas = 0;
		return undefined;
	});

	/** Texto que se repite en periodo fijo: lo ultimo que escribe ya salio igual, seguido, doce veces o mas. */
	function atascado(t: string) {
		const fin = t.slice(-80);
		if (t.length < 2500 || new Set(fin.trim()).size < 8) return false;
		const p = t.length - 80 - t.lastIndexOf(fin, t.length - 81);
		const veces = Math.max(12, Math.ceil(1500 / Math.max(1, p)));      // doce veces, y 1.500 letras como poco
		if (p <= 0 || p > 700 || t.length < p * veces + 80) return false;
		for (let i = 1; i <= veces; i++) if (t.slice(t.length - 80 - p * i, t.length - p * i) !== fin) return false;
		return true;
	}
	let desde = 0;
	pi.on("message_start", async () => { escrito = ""; desde = 0; });
	pi.on("message_update", async (event, ctx) => {
		const d = (event.assistantMessageEvent as { delta?: string }).delta;
		if (typeof d !== "string") return;
		escrito = (escrito + d).slice(-9000);
		desde += d.length;
		if (desde < 400) return;
		desde = 0;
		if (atascado(escrito)) corta("repite sin parar el mismo trozo de texto", ctx);
	});

	pi.on("tool_result", async (event) => {
		const k = event.toolName + JSON.stringify(event.input);
		if (!event.isError && (event.toolName === "write" || event.toolName === "edit")) {
			hechas = new Map();
			fallidas = new Map();
		}
		const t = event.content.map((c) => (c.type === "text" ? c.text : "")).join("\n");
		const extra: string[] = [];
		if (event.isError) {
			fallidas.set(k, { n: (fallidas.get(k)?.n ?? 0) + 1, t: Date.now() });
			if (event.toolName === "bash" && /timed out|timeout/i.test(t)) {
				extra.push("La orden no termina sola. Si es un servidor, lanzalo con la herramienta «servicio». Si pide algo por teclado, dale la entrada con un echo.");
			}
			if (event.toolName === "edit" && /must match exactly|Could not find/i.test(t)) {
				extra.push("El texto no coincide. Vuelve a leer esa parte del fichero con read y copia el trozo tal cual, o escribe el fichero entero con write.");
			}
		}
		if (!event.isError && (event.toolName === "write" || event.toolName === "edit")) {
			const p = (event.input as { path?: string }).path;
			if (p) {
				const a = path.resolve(process.cwd(), p);
				const r = await pi.exec("python3", [`${AQUI}/fija.py`, "--fichero", a], { timeout: 90000 });
				if (r.code === 1 && r.stdout.trim()) extra.push(`OJO, ${p} tiene un error de sintaxis y asi no funciona: ${r.stdout.trim().slice(0, 700)}`);
			}
		}
		if (!extra.length) return undefined;
		return { content: [...event.content, { type: "text" as const, text: "\n" + extra.join("\n") }] };
	});

	/** Nadie termina sin entregar lo de su papel. Tres avisos; despues decide el capataz. */
	pi.on("agent_before_settle", async (event) => {
		let falta = "";
		if (PAPEL === "planificador" && !entregado.has("plan")) falta = "Todavia no has entregado el plan. Llama a la herramienta «plan» con todo.";
		if (PAPEL === "critico" && !entregado.has("objecion")) falta = "Todavia no has entregado nada. Llama a la herramienta «objecion», con las listas vacias si no hay nada que corregir.";
		if (PAPEL === "arbitro" && !entregado.has("dictamen")) falta = "Todavia no has decidido. Ejecuta lo que necesites y llama a la herramienta «dictamen».";
		if (PAPEL === "cronista" && !entregado.has("leccion")) falta = "Llama a la herramienta «leccion», con la lista vacia si no hay ninguna.";
		if (PAPEL === "examinador") {
			const f = PENDIENTES.filter((c) => !entregado.has(c));
			if (f.length) falta = `Te faltan criterios sin prueba: ${f.join(", ")}. Haz la de ${f[0]} con la herramienta «prueba».`;
		}
		if (!falta || avisosFin >= (PAPEL === "examinador" ? 12 : 3)) return undefined;
		avisosFin += 1;
		return { entries: [...event.entries, { type: "custom_message" as const, customType: "capataz", content: falta, display: true }], continue: true };
	});

	pi.on("session_start", async () => {
		mkdirSync(path.dirname(SALIDA), { recursive: true });
		if (!existsSync(ENCARGO)) mkdirSync(ENCARGO, { recursive: true });
	});
}
