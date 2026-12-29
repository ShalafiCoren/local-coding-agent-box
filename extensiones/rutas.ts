/**
 * Rutas de la caja de agentes locales.
 *
 * 1. «work/x» pasa a «x». La carpeta del agente se monta en /work, que es el directorio
 *    actual. Medido: el modelo llamo a write con «work/hola.txt» y el fichero
 *    acabo en /work/work/hola.txt, aunque en su respuesta dijo «/work/hola.txt». Las normas
 *    solo bajan la probabilidad; esto lo corrige siempre. Si la carpeta tiene de verdad una
 *    subcarpeta llamada igual, no se toca.
 * 2. No se escribe en /agente ni en /sesiones: son la configuracion y los registros de la
 *    caja, montados desde fuera de la carpeta del agente.
 * 3. Una ruta de Windows de la carpeta pasa a su ruta en la caja. caja.py da
 *    la carpeta en CAJA_WINDOWS, y «C:\...\proyecto\notas.txt» pasa a «notas.txt». Sin
 *    esto, medido con prueba_rutas.py, write creo en la carpeta un fichero
 *    llamado «CUsersusuario...carpetainforme.md». Vale para las herramientas con «path»
 *    (read, write, edit, ls, find, grep). Dentro de una orden de bash no se toca nada.
 * 4. La ruta de Windows sale en pantalla. Con solo «/work/INFORME_SPEEDRUN.md», quien usa
 *    la caja no sabe donde esta eso. El pie de Pi dice que es
 *    /work, y cada fichero que escriben write o edit sale una vez con su ruta de Windows.
 *    Lo hace el codigo, no una norma: el modelo no ve rutas de Windows ni cambia lo que
 *    hace.
 *
 * Sin CAJA_WINDOWS (Pi fuera de la caja, o una caja vieja), 3 y 4 no hacen nada.
 * La prueba es prueba_rutas.py: no usa el motor, con un modelo simulado.
 *
 * La copia buena vive en la carpeta extensiones de la caja; caja.py la copia a la
 * configuracion de Pi en cada arranque.
 */

import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { existsSync } from "node:fs";
import * as path from "node:path";

const PROTEGIDAS = ["/agente", "/sesiones"];
const WINDOWS = (process.env.CAJA_WINDOWS ?? "").replace(/[\\/]+$/, "");
const AVISADOS = new Set<string>();

/** «C:\...\carpeta\x\y» -> «x/y». Admite «/» y separadores dobles, y no mira mayusculas,
 *  como Windows. undefined si la ruta no es de la carpeta. */
function deWindows(p: string): string | undefined {
	if (!WINDOWS) {
		return undefined;
	}
	const q = p.replace(/[\\/]+/g, "\\");
	const base = WINDOWS.replace(/[\\/]+/g, "\\");
	if (q.toLowerCase() === base.toLowerCase()) {
		return ".";
	}
	if (!q.toLowerCase().startsWith(base.toLowerCase() + "\\")) {
		return undefined;
	}
	return q.slice(base.length + 1).split("\\").join("/");
}

/** Ruta absoluta de la caja -> ruta de Windows. Solo dentro de la carpeta. */
function aWindows(absoluta: string): string | undefined {
	const cwd = process.cwd();
	if (!WINDOWS) {
		return undefined;
	}
	if (absoluta === cwd) {
		return WINDOWS;
	}
	if (!absoluta.startsWith(cwd + "/")) {
		return undefined;
	}
	return WINDOWS + "\\" + absoluta.slice(cwd.length + 1).split("/").join("\\");
}

/** La ruta que da el modelo, con 3 y 1 aplicadas. Dos pasadas dan lo mismo que una. */
function corrige(original: string): string {
	const w = deWindows(original);
	if (w !== undefined) {
		return w;
	}
	const cwd = process.cwd();
	const nombre = path.basename(cwd);
	let p = original.startsWith("./") ? original.slice(2) : original;
	const sobra = !path.isAbsolute(p) && (p === nombre || p.startsWith(nombre + "/"));
	if (sobra && !existsSync(path.join(cwd, nombre))) {
		p = p === nombre ? "." : p.slice(nombre.length + 1);
	}
	return p;
}

export default function (pi: ExtensionAPI) {
	pi.on("session_start", async (_event, ctx) => {
		if (WINDOWS && ctx.hasUI) {
			ctx.ui.setStatus("carpeta", `${process.cwd()} = ${WINDOWS}`);
		}
	});

	pi.on("tool_call", async (event, _ctx) => {
		const input = event.input as { path?: unknown };
		if (!input || typeof input.path !== "string") {
			return undefined;
		}
		const cwd = process.cwd();
		const p = corrige(input.path);
		input.path = p;

		const absoluta = path.resolve(cwd, p);
		const escribe = event.toolName === "write" || event.toolName === "edit";
		if (escribe && PROTEGIDAS.some((d) => absoluta === d || absoluta.startsWith(d + "/"))) {
			return {
				block: true,
				reason: `No se escribe en ${absoluta}: es la configuracion de la caja. ` +
					`Tu carpeta es el directorio actual (${cwd}); usa rutas como informe.md.`,
			};
		}
		return undefined;
	});

	pi.on("tool_result", async (event, ctx) => {
		if (!WINDOWS || !ctx.hasUI || event.isError) {
			return undefined;
		}
		if (event.toolName !== "write" && event.toolName !== "edit") {
			return undefined;
		}
		const input = event.input as { path?: unknown };
		if (!input || typeof input.path !== "string") {
			return undefined;
		}
		const w = aWindows(path.resolve(process.cwd(), corrige(input.path)));
		if (w && !AVISADOS.has(w)) {
			AVISADOS.add(w);
			ctx.ui.notify(`En Windows: ${w}`, "info");
		}
		return undefined;
	});
}
