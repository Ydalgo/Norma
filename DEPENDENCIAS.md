# Dependencias de NORMA

Este documento declara de forma explícita las dependencias de runtime, sistema, compilación y ecosistema de NORMA, alineado con [NORMA/norma/dependencias.py](NORMA/norma/dependencias.py).

## 1. Runtime Python

- **Intérprete obligatorio:** Python `>= 3.9` (referencia: `3.12`).
- **Paquetes Python externos en runtime:** **0** (`DEPENDENCIAS_PYTHON_OBLIGATORIAS = ()`, 100 % biblioteca estándar).
- **Dependencias de compilación (build):** `setuptools>=61`.

## 2. Dependencias de sistema obligatorias

| Dependencia | Mínimo recomendado | Uso en NORMA | Gestión en instalación |
|---|---|---|---|
| **`git`** | `>= 2.25` | Recorrido con `.gitignore` (`core/walker.py`), análisis de cambios (`cambios`, `comparar`, `verificar`), procedencia en `sello/v1`, rama en `runs.jsonl`, verificación DCO y `norma update`. | **Automatizada** en `instalar.ps1`, `instalar.sh` y `norma setup` (`core/git_setup.py`). |

### Política obligatoria durante la instalación de NORMA

Al instalar NORMA (`.\instalar.ps1`, `bash instalar.sh` o `norma setup`), el proceso debe automatizar los siguientes pasos para `git`:

1. **Detección:** comprobar `git` en `PATH` y en las rutas de instalación estándar del sistema operativo (en Windows incluye `Program Files\Git\cmd`, `LocalAppData\Programs\Git\cmd` y `MinGit\cmd`).
2. **Descarga e instalación automática si falta:** invocar sin shell el gestor nativo disponible en el sistema:
   - **Windows:** `winget` (`Git.Git`), con respaldo en `choco` o `scoop`.
   - **Linux:** `apt-get`, `dnf`, `yum`, `pacman`, `zypper` o `apk`.
   - **macOS:** `brew` (`brew install git`).
   - Si no existe gestor disponible o falla la red, informar con claridad y enlazar la descarga oficial (`https://git-scm.com/downloads`) sin continuar en falso.
3. **Configuración segura no destructiva:**
   - Si `init.defaultBranch` no está configurado globalmente, fijar `main`.
   - Comprobar `user.name` y `user.email` (obligatorios para commits con firma DCO `-s`). **Nunca** se inventa ni se escribe una identidad falsa; si faltan, se solicita al usuario en consola interactiva o se emite aviso explícito con el comando exacto para fijarlos.

## 3. Ecosistema opcional e interoperable

| Herramienta | Rol | Obligatoria |
|---|---|---|
| **`gtm`** ([GitHub Token Manager](https://github.com/Ydalgo/GitHub-Token-Manager)) | Autenticación OAuth/GitHub App, `gtm ship`, `gtm status` y backups locales append-only sin exponer tokens. | Opcional (recomendada para operaciones remotas) |
| **`gt`** (Guarda Tokens) | Lectura y búsqueda acotada para ahorro de tokens. | Opcional |

## 4. Verificadores `DEV-TOOL` opcionales por lenguaje (opt-in)

Solo se ejecutan si el proyecto activa `verificar.dev_tools` en `.norma/config.json`:

- Python: `ruff`, `mypy`, `pytest`
- TypeScript / JavaScript: `tsc`, `eslint`, `prettier`
- Rust: `cargo` (`clippy`)
- Go: `go` (`go vet`), `staticcheck`
- C / C++: `clang-tidy`, `clang-format`
- C#: `dotnet`
- Java: `checkstyle`, `spotbugs`
- PHP: `phpstan`, `php-cs-fixer`
- SQL / CSS / HTML / Shell: `sqlfluff`, `stylelint`, `html5validator`, `shellcheck`
