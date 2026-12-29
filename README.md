# local-coding-agent-box

A coding agent that writes whole programs with a **local** language model, inside a container
that sees **one folder only**. A foreman process (`capataz`) drives the model through separate
sessions and does not stop until executed tests pass. A bench of nine tasks with hidden tests
measures how well it works.

Windows 11 only. The user interface, the prompts and the code comments are in Spanish.

## What it does

- **The box.** `caja.py` starts the agent harness (the [Pi coding agent](https://www.npmjs.com/package/@earendil-works/pi-coding-agent),
  or Letta Code) inside a `wslc` container. The container mounts the chosen Windows folder as
  `/work`, plus the harness configuration and the session logs. For a whole job it also mounts
  the foreman's state, the shared lessons and the foreman's own code, read-only. All of these
  live outside the folder, and nothing else of the disk is visible.
- **The engine.** A local `llama-server` (llama.cpp) on the host, OpenAI-compatible. The box
  starts it if it is not running, with the options of the model's entry in `modelos.json`, and
  stops it on exit, by PID, only if it started it.
- **The foreman.** For a job ("make me a web page to track expenses"), `capataz/capataz.py`
  runs inside the box and splits the work into fresh sessions with one role each: analyst,
  planner, critic, builder, examiner, adversary, arbiter, fixer and chronicler. Every criterion
  gets a test that uses the program like a person would (Playwright and Chromium for web pages).
  The builder never touches the tests. The final report (`ENTREGA.md`) comes from the test
  results, not from what the model says. What was learned goes to `MEMORIA.md` and to a lessons
  file shared by all jobs.
- **Delivery.** If the delivered program is a web page or a local web app, the box leaves an
  `Abrir <title>.lnk` shortcut in the folder. `abre_web.py` runs the program inside the box,
  opens it in a Chrome or Brave app window and shuts everything down when the window closes.
- **The bench.** `banco-encargos/` holds nine tasks written as a person would write them, a
  hidden test ("vara") per task, a reference solution per task, and `mutaciones.py`, which
  breaks each reference on purpose to prove that the hidden test sees the fault, and adds valid
  variants that must not lower the score.

## Why it is useful

- A harness with a shell on the host can read and write the whole disk. Here the agent works as
  root inside a container that only mounts one folder.
- A local model often says "done" without having run anything. Here the model never decides
  when the work is finished: tests that run decide.
- Long jobs survive: the foreman state lives outside the folder and a job can be resumed
  (`--sigue`, or `/retoma` in the chat). The bench can resume after a reboot (`--reanuda`).
- Closing the window does not leave the model loaded: `pasarela.py` watches the box process
  and cleans up the container and the engine.

## Requirements

- Windows 11 with WSL and its container tool `wslc` (looked up in the `PATH`, then in
  `%ProgramFiles%\WSL\wslc.exe`). Run the box from a normal console, not an administrator one:
  wslc keeps containers per permission level.
- Python 3.11 or newer on the host (the scripts run with `python -P`). No extra packages,
  except Pillow for `banco-encargos/galeria.py`.
- llama.cpp `llama-server` and a GGUF model. The command uses `--jinja`, `--reasoning off`,
  `-fa on`, `--cache-ram`, `--kv-unified` and, with a vision projector, `--mmproj`, so use a
  recent build.
- Internet access to build the container images (npm, PyPI, GitHub).
- Optional: Chrome or Brave for `abre_web.py`, Windows Terminal for the chat, `nvidia-smi` for
  the VRAM numbers of `mide_contexto.py`, and Node 23.6 or newer on the host for one offline
  test.

## Installation

```bat
git clone <this repository>
cd local-coding-agent-box

rem The general image: Pi, Letta Code, Python tools, Playwright with Chromium, PowerShell 7
wslc build -t agentes-locales:2 imagen

rem Optional, for the "ciber" and "reversing" profiles: built on top of the general image
wslc build -t agentes-seguridad:1 imagen-seguridad

rem Your models
copy modelos.ejemplo.json modelos.json
```

Edit `modelos.json`: `carpeta` is the folder with your `.gguf` files, `preferidos` is the
order of preference, and each entry under `modelos` says how to serve that model (the
`llama-server` to use, extra options, context size, slots, vision projector and sampling).
`modelos.json` is in `.gitignore`.

## Configuration

Everything comes from environment variables with a default value (`ajustes.py`):

| variable | meaning | default |
|---|---|---|
| `CAJA_DATOS` | data folder: sessions, configuration, foreman state, lessons, projects, bench results | `~/agente-local` |
| `CAJA_WSLC` | path to `wslc.exe` | from `PATH`, then `%ProgramFiles%\WSL` |
| `CAJA_IMAGEN` | image of the general profile | `agentes-locales:2` |
| `CAJA_IMAGEN_SEGURIDAD` | image of the `ciber` and `reversing` profiles | `agentes-seguridad:1` |
| `CAJA_PUERTO` | engine port on the host | `8099` |
| `CAJA_PUERTO_MEDIDA` | port used by `mide_contexto.py`; the box does not start while it is busy | `8098` |
| `CAJA_CONTEXTO` | context size when the model entry does not set one | `65536` |
| `CAJA_MODELOS` | the models file | `modelos.json` next to `ajustes.py` |
| `CAJA_MODELOS_DIR` | folder of the `.gguf` files | the `carpeta` of the models file |
| `CAJA_MODELO` | the model to serve | the first of `preferidos` found on disk |
| `CAJA_LLAMA_SERVER` | default `llama-server` | `llama-server` from `PATH` |
| `CAJA_MOTOR_HOST` | where the container finds the engine | `host.wslc.internal` |
| `CAJA_PUERTOS_TARJETA` | ports of other GPU programs; while one answers, the box and the bench give way | `8188` |
| `CAJA_SERVICIOS_PROTEGIDOS` | comma-separated URLs of host services that must refuse a request without a key | none |
| `CAJA_PROTEGIDAS` | `;`-separated folders where the box must never open | none |

`capataz/motor.json` sets how many foreman sessions may run at the same time (`ranuras`).

## Usage

```bat
rem The menu: new folder, last folder or another one, then a chat with the agent
python -P caja.py --menu

rem One task, no chat
python -P caja.py --carpeta C:\path\to\folder "write a script that renames my photos by date"

rem A whole job, driven by the foreman until the tests pass (up to 5 hours by default)
python -P caja.py --carpeta C:\path\to\folder --encargo "make me a web page to track my expenses"
python -P caja.py --carpeta C:\path\to\folder --sigue

rem Other profiles (task or chat only, no foreman)
python -P caja.py --menu --perfil ciber
python -P caja.py --menu --perfil reversing

rem Letta Code instead of Pi
python -P caja.py --menu --arnes letta
```

In the chat, a request to build or fix something goes to the foreman automatically
(`extensiones/encargo.ts`). `/encargo <request>` sends it to the foreman without asking the
model, `/para` stops it, `/retoma` resumes it, and `/` lists the prepared task templates
(`plantillas/`).

Other tools:

- `abre_web.py`: open a program written by the agent (what the `.lnk` shortcuts call).
- `banco-encargos/banco.py`: run the bench. `--modo nuevo` uses the foreman, `--modo suelto`
  a single task without it, and `--modo viejo` an older copy of `caja.py` named in
  `BANCO_CAJA_VIEJA`. `--resumen` prints the results, `--para` and `--adelante` pause and
  resume it, and `--reanuda` continues after a cut. To continue after a reboot, add a logon
  task in Task Scheduler that runs `wscript.exe` with the full path of
  `banco-encargos\banco.vbs` and the argument `--reanuda`.
  `galeria.py` builds a screenshot page of a run, `revara.py` re-scores runs with today's hidden
  tests, and `calibra.sh` runs one hidden test.
- `mide_contexto.py`: how much context the engine holds, what it costs in VRAM and speed, and
  whether the model still finds a "needle" far back in the text.
- `agente.py`: the simplest tool-calling loop. **It runs on the host, without the box.**

## Network and security

- With the default wslc settings, the container reaches **everything that listens on the
  host's 127.0.0.1** through `host.wslc.internal`. Before opening the box, `caja.py` sends a
  GET without a key to each URL in `CAJA_SERVICIOS_PROTEGIDOS`. Every URL must answer 401 or
  403, or have nothing listening. Otherwise the box does not start.
- To cut the host loopback entirely, set `session.hostLoopback: none` in
  `%LOCALAPPDATA%\wslc\settings.yaml` and `CAJA_MOTOR_HOST=switch`. The container then reaches
  only `pasarela.py`, which publishes the engine port on the IP of the "vEthernet (Default
  Switch)" adapter.
- The container has internet access (curl, npm and pip need it), and the agent is root inside
  it.
- The box refuses to open on a drive root, on the user profile, on the Windows, Program Files
  and ProgramData folders, on its own folders, on `~/.ssh`, on `~/.claude` and on any folder in
  `CAJA_PROTEGIDAS`, and on any folder that contains one of them.
- `agente.py` executes shell commands on the host with your permissions.

## Tests

Tests that need neither the container nor the model:

```bat
python -P prueba_sin_modelo.py            & rem models file, engine start/stop by PID, protected services, folders
python -P pasarela.py --prueba            & rem an echo server behind the gateway
python -P agente.py --prueba              & rem the host loop writes, edits and runs, and stays in its folder
python -P prueba_arnes.py control         & rem the harness bench passes a good box and fails a bad one
python -P prueba_windows.py --solo-carpetas
node --no-warnings prueba_programa.mjs    & rem Node 23.6 or newer
cd capataz
python -P prueba_textos.py
cd ..\banco-encargos
python -P prueba_banco.py
cd ..
```

Tests that need `wslc` and the images: `prueba_windows.py` (without `--solo-carpetas`),
`prueba_rutas.py`, `prueba_encargo.py`, and in `capataz/` `prueba_capataz.py`,
`prueba_suyo.py`, `prueba_herramientas.py` and `prueba_mata_prueba.py`.
`abre_web.py <folder> <script> --prueba` also needs Chrome or Brave, and the model unless you
add `--sin-motor`. Tests that need the model: `prueba_motor.py`, `prueba_clasifica.mjs` (run
by `prueba_motor.py clasifica`) and `prueba_ventana.py`.

## Limits

- Windows only: it uses `msvcrt`, the Windows API through `ctypes`, PowerShell and wslc.
- The container is limited to 7 GB of memory.
- The quality of the programs depends on the model. The foreman makes the model check its work;
  it cannot make a weak model strong.
- When no container is left, the box ends the wslc session and stops `wslcsession.exe` by image
  name. It does not do that while any other container is alive.
- Spanish only: the prompts, the role files and the task templates.

## License

MIT, see `LICENSE`. `banco-encargos/referencia/repo/` is a copy of
[2048](https://github.com/gabrielecirulli/2048) by Gabriele Cirulli (MIT, its `LICENSE.txt` is
included), with a dark mode added as the reference solution of one task. It ships the Clear Sans
web fonts, which are under the Apache License 2.0.

## En español

`local-coding-agent-box` es un agente que escribe programas enteros con un modelo local, dentro
de un contenedor de `wslc` que solo ve una carpeta. Un capataz lo guía en sesiones separadas:
analiza, planifica, construye, prueba, ataca y arregla. No termina hasta que las pruebas pasan.
El parte final sale de las pruebas, no de lo que dice el modelo. El banco de `banco-encargos/`
mide el resultado con nueve encargos y unas pruebas que el agente no ve.

Para empezar: construye la imagen (`wslc build -t agentes-locales:2 imagen`), copia
`modelos.ejemplo.json` como `modelos.json`, pon ahí tus modelos y abre el menú con
`python -P caja.py --menu`. La configuración sale de variables de entorno (tabla de arriba y
`ajustes.py`). Funciona solo en Windows 11, y los textos y los comentarios están en español.
