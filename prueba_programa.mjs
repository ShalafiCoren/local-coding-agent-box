// Prueba de programa() de encargo.ts: ¿esta llamada escribe codigo en la carpeta? Sin el motor.
// Dentro de la caja: node /p/prueba_programa.mjs   (la lanza prueba_encargo.py)
// En Windows, con Node 23.6 o mas nuevo:  node --no-warnings prueba_programa.mjs
import { programa } from "./extensiones/encargo.ts";
const CASOS = [
	[1, "write", { path: "app.py" }], [1, "edit", { path: "/work/web/index.html" }], [1, "write", { path: "Juego.JS" }],
	[1, "bash", { command: "cat > juego.js <<'EOF'\nlet a=1\nEOF" }], [1, "bash", { command: "mkdir -p web && echo hola > web/x.html" }],
	[1, "bash", { command: "printf 'x' | tee -a \"run.sh\"" }], [1, "bash", { command: "cat <<'EOF' > '/work/a.py'\n1\nEOF" }],
	[0, "write", { path: "/tmp/cuenta.py" }], [0, "write", { path: "notas.md" }], [0, "write", { path: "lista.csv" }],
	[0, "bash", { command: "python3 -c 'print(1)' 2>/dev/null" }], [0, "bash", { command: "du -sh . && ls *.py" }],
	[0, "bash", { command: "python3 ver.py > salida.txt" }], [0, "bash", { command: "cat > /tmp/a.py <<EOF\n1\nEOF" }],
	[0, "bash", { command: "grep -rn 'x' --include=*.py . 2>&1 | head" }], [0, "bash", { command: "node -e 'const f=(a)=>a.js'" }],
	[0, "read", { path: "app.py" }],
];
let bien = 0;
for (const [debe, h, e] of CASOS) { const r = programa(h, e); if (r === !!debe) bien++; else console.log("  MAL ", h, JSON.stringify(e), "->", r); }
console.log(`  ${bien === CASOS.length ? "OK   " : "FALLA"} distingue escribir codigo de lo demas: ${bien} de ${CASOS.length}`);
process.exit(bien === CASOS.length ? 0 : 1);
