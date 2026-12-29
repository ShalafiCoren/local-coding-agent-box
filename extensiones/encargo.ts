/**
 * En la conversacion: distingue una pregunta de un encargo, y el encargo se lo da al capataz.
 *
 * El usuario escribe lo que quiere y ya esta. Si es una pregunta, contesta el modelo como siempre.
 * Si pide crear, cambiar o arreglar algo, lo lleva `capataz.py`: planifica, construye, examina,
 * ataca y arregla en sesiones separadas, y no termina hasta que las pruebas pasan. Mientras
 * tanto, aqui se ve por donde va.
 *
 * Si el modelo toma un encargo por charla y se pone a escribir codigo, se le para y el mensaje pasa
 * al capataz: en la conversacion nadie prueba lo que hace, y asi salieron los primeros programas.
 *
 *   lo que escriba mientras trabaja   se apunta y lo lee la sesion siguiente
 *   /encargo <que>                    lo manda al capataz sin preguntar que es
 *   /para                             lo para; lo hecho se queda
 *   /retoma                           sigue el que quedo a medias, o lo que quedo por arreglar
 *
 * Solo actua en la conversacion (tui). Con `caja.py "tarea"` y en las sesiones del capataz no
 * hace nada.
 */

import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";
import { type ChildProcess, spawn } from "node:child_process";
import { appendFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";

const MOTOR = process.env.MOTOR ?? "";
const CAPATAZ = "/caja/capataz/capataz.py";
const ESTADO = "/encargo/estado.json";

/** «charla» o «encargo». Si el motor no contesta, charla: es lo que habia antes. */
export async function queEs(mensaje: string, antes: string): Promise<string> {
	const guia = "El usuario habla con un programador que vive en su ordenador. Clasifica su ultimo mensaje.\n" +
		"encargo: quiere que se cree, cambie, arregle, traduzca, investigue o termine algo, y el resultado es un programa, " +
		"una pagina, un fichero o un trabajo de rato. Tambien si se queja de que algo no funciona o pide mejorarlo.\n" +
		"charla: pregunta algo, saluda, pide una explicacion, ver un fichero, la hora, un dato o una orden de un momento.\n\n" +
		"«tienes acceso a internet?» charla. «que hora es» charla. «en que esta el proyecto?» charla. «abre el informe» charla.\n" +
		"«como funciona el menu?» charla. «hazme una web para apuntar gastos» encargo. «ponle sonido» encargo.\n" +
		"«no me guarda los datos» encargo. «haz ese y testea que funcione» encargo. «busca por internet ejemplos y hazme un informe» encargo.";
	try {
		const r = await fetch(`${MOTOR}/chat/completions`, {
			method: "POST", headers: { "Content-Type": "application/json" }, signal: AbortSignal.timeout(60000),
			body: JSON.stringify({
				messages: [{ role: "system", content: guia }, { role: "user", content: (antes ? `Lo ultimo que le dijo el programador: ${antes.slice(-500)}\n\n` : "") + `Mensaje del usuario: ${mensaje}` }],
				temperature: 0, max_tokens: 30, chat_template_kwargs: { enable_thinking: false },
				response_format: { type: "json_schema", json_schema: { name: "tipo", schema: { type: "object", properties: { tipo: { enum: ["charla", "encargo"] } }, required: ["tipo"] } } },
			}),
		});
		const d = (await r.json()) as { choices: { message: { content: string } }[] };
		return JSON.parse(d.choices[0].message.content).tipo;
	} catch {
		return "charla";
	}
}

const CODIGO = "(?:py|[mc]?js|tsx?|jsx|html?|css|sh|ps1|bat|cmd|vbs|java|cpp|cs|go|rs|php|rb|sql)";

/** ¿Esta llamada escribe codigo en la carpeta? Lo de /tmp son cuentas del modelo, y un .md es un texto. */
export function programa(herramienta: string, entrada: { path?: string; command?: string }): boolean {
	if (herramienta === "write" || herramienta === "edit") return new RegExp(`\\.${CODIGO}$`, "i").test(entrada.path ?? "") && !/^\/tmp\//.test(entrada.path ?? "");
	if (herramienta !== "bash") return false;
	return Array.from((entrada.command ?? "").matchAll(new RegExp(`(?:(?<![=-])>|\\btee(?:\\s+-a)?)\\s*["']?([^\\s"'|;&<>]+\\.${CODIGO})\\b`, "gi"))).some((m) => !/^\/(tmp|dev)\//.test(m[1]));
}

export default function (pi: ExtensionAPI) {
	let obra: ChildProcess | undefined;
	let ui: ExtensionContext["ui"] | undefined;
	let ultimo = "";
	let charla = "";                                  // el ultimo mensaje del usuario que se tomo por charla
	let lineas: string[] = [];

	const pinta = () => {
		ui?.setWidget("capataz", obra ? ["", ...lineas.slice(-9), "  Escribe si quieres añadir algo. /para lo para."] : undefined);
	};

	/** Solo lo que tiene pantalla lleva icono; lo pone caja.py (acceso). */
	const conIcono = (): boolean => {
		try {
			const e = JSON.parse(readFileSync("/encargo/entrega.json", "utf8"));
			return Boolean(e.puerto) || /\.html?$/.test(e.principal ?? "");
		} catch {
			return false;
		}
	};

	function lanza(args: string[]) {
		lineas = [];
		obra = spawn("python3", ["-u", CAPATAZ, ...args], { stdio: ["ignore", "pipe", "pipe"], detached: true });
		let resto = "";
		const lee = (b: Buffer) => {
			const p = (resto + b.toString("utf8")).split("\n");
			resto = p.pop() ?? "";
			lineas.push(...p.filter((x) => x.trim()).map((x) => "  " + x.slice(0, 150)));
			ui?.setStatus("capataz", "trabajando en el encargo");
			pinta();
		};
		obra.stdout?.on("data", lee);
		obra.stderr?.on("data", lee);
		obra.on("close", (codigo) => {
			obra = undefined;
			ui?.setStatus("capataz", undefined);
			pinta();
			const parte = codigo === 0 && existsSync("/work/ENTREGA.md") ? readFileSync("/work/ENTREGA.md", "utf8")
				: `El encargo se ha parado (codigo ${codigo}). Lo hecho esta en la carpeta. /retoma para seguir.\n\n${lineas.slice(-6).join("\n")}`;
			pi.sendMessage({ customType: "entrega", content: parte, display: true }, { triggerTurn: false });
			ui?.notify(codigo === 0 ? `Encargo terminado. El parte esta en ENTREGA.md${conIcono() ? " y el icono para abrirlo, en la carpeta" : ""}.` : "El encargo se ha parado.", "info");
		});
		pinta();
	}

	function encarga(pedido: string) {
		writeFileSync("/encargo/pedido-nuevo.md", pedido + "\n");
		pi.sendMessage({
			customType: "encargo", display: true,
			content: `Encargo: ${pedido}\n\nLo hago por mi cuenta: plan, construccion, pruebas y arreglos hasta que funcione. Puede tardar horas. Aqui abajo ves por donde voy.`,
		}, { triggerTurn: false });
		lanza(["--pedido-de", "/encargo/pedido-nuevo.md"]);
	}

	/** Con un mensaje corto («arreglalo»), lo que se acababa de hablar dice de que va. */
	const conContexto = (t: string) => (ultimo && t.length < 80 ? `${t}\n\n(Lo dice despues de este mensaje tuyo: «${ultimo.slice(-900)}»)` : t);

	pi.registerCommand("encargo", {
		description: "Encarga un programa o un cambio: lo hace entero y lo prueba",
		handler: async (args, ctx) => {
			ui = ctx.ui;
			if (obra) ctx.ui.notify("Ya hay un encargo en marcha. /para lo para.", "warning");
			else if (args.trim()) encarga(args.trim());
			else ctx.ui.notify("Escribe que quieres: /encargo una pagina para apuntar gastos", "info");
		},
	});
	pi.registerCommand("para", {
		description: "Para el encargo en marcha. Lo hecho se queda",
		handler: async (_args, ctx) => {
			if (!obra?.pid) return ctx.ui.notify("No hay ningun encargo en marcha.", "info");
			process.kill(-obra.pid, "SIGTERM");
			spawn("sh", ["-c", "sleep 2; for e in /proc/[0-9]*/environ; do grep -qz CAPATAZ_HIJO=1 $e 2>/dev/null && kill -9 $(echo $e | cut -d/ -f3); done"], { stdio: "ignore" });
		},
	});
	pi.registerCommand("retoma", {
		description: "Sigue el encargo que quedo a medias",
		handler: async (_args, ctx) => {
			ui = ctx.ui;
			if (obra) ctx.ui.notify("Ya hay un encargo en marcha.", "info");
			else lanza(["--sigue"]);
		},
	});

	/** Lo que el capataz tiene sin acabar en esta carpeta, dicho en una frase; "" si nada. */
	const pendiente = (): string => {
		try {
			const e = JSON.parse(readFileSync(ESTADO, "utf8"));
			if (!e.pedidos?.length) return "";
			return !e.terminado ? "Hay un encargo a medias en esta carpeta." : e.completo === false ? "El ultimo encargo se entrego con cosas por arreglar o revisar." : "";
		} catch {
			return "";                                    // carpeta nueva
		}
	};

	pi.on("session_start", async (_e, ctx) => {
		if (ctx.mode !== "tui" || !existsSync(CAPATAZ)) return;
		ui = ctx.ui;
		if (pendiente()) ctx.ui.notify(`${pendiente()} /retoma lo sigue.`, "info");
	});

	pi.on("message_end", async (e) => {
		if (e.message.role === "assistant") {
			ultimo = e.message.content.map((c) => (c.type === "text" ? c.text : "")).join(" ").trim() || ultimo;
		}
	});

	pi.on("input", async (event, ctx) => {
		if (ctx.mode !== "tui" || event.source !== "interactive" || !existsSync(CAPATAZ)) return { action: "continue" };
		ui = ctx.ui;
		const t = event.text.trim();
		const directa = t.match(/^\/(programa|pagina)\s+([\s\S]+)/);
		if (obra && !t.startsWith("/")) {
			appendFileSync("/encargo/notas.md", `- ${t.split(/\s+/).join(" ")}\n`);
			ctx.ui.notify("Apuntado. Lo tiene en cuenta en el paso siguiente.", "info");
			return { action: "handled" };
		}
		if (directa && obra) {                                // antes pasaba al modelo, que programaba a la vez en la misma carpeta
			ctx.ui.notify("Ya hay un encargo en marcha. Escribe sin / lo que quieras añadirle, o /para para dejarlo.", "warning");
			return { action: "handled" };
		}
		if (directa) {
			encarga(directa[1] === "pagina" ? `Una pagina web de un solo fichero: ${directa[2]}` : directa[2]);
			return { action: "handled" };
		}
		charla = "";
		if (/^\/sigue\b/.test(t) && !obra) {                // la plantilla de antes seguia programando aqui, sin pruebas
			if (pendiente()) {
				lanza(["--sigue"]);
				return { action: "handled" };
			}
			charla = "Sigue con el ultimo trabajo de esta carpeta. Lo que hay y lo que falta esta en MEMORIA.md.";
			return { action: "continue" };
		}
		if (t.startsWith("/") || t.length < 8) return { action: "continue" };
		ctx.ui.setStatus("capataz", "leo lo que pides");
		const tipo = await queEs(t, ultimo);
		ctx.ui.setStatus("capataz", undefined);
		if (tipo !== "encargo") {
			charla = t;
			return { action: "continue" };
		}
		encarga(conContexto(t));
		return { action: "handled" };
	});

	pi.on("tool_call", async (event, ctx) => {
		if (ctx.mode !== "tui" || obra || !charla || !programa(event.toolName, event.input as { path?: string; command?: string })) return;
		const pedido = conContexto(charla);
		charla = "";
		ctx.abort();
		setTimeout(() => encarga(pedido), 200);
		return { block: true, reason: "Esto es un encargo: lo hace el capataz, que lo construye y lo prueba." };
	});

	pi.on("session_shutdown", async () => {
		if (obra?.pid) try { process.kill(-obra.pid, "SIGTERM"); } catch { /* ya no esta */ }
	});
}
