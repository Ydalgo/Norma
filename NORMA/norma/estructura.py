# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Estructura estandar de git y GitHub para proyectos que adoptan el estandar."""

import json
import shutil
from datetime import date
from pathlib import Path

from .core.output import build_result

TIPO = "estructura"

PLANTILLAS = Path(__file__).resolve().parent / "plantillas"

_GITIGNORE = """\
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
dist/
*.egg-info/
.eggs/
.venv/
venv/
env/
ENV/
.pytest_cache/
.mypy_cache/
.ruff_cache/
.coverage
.coverage.*
htmlcov/

# Secretos y configuracion local
.env
.env.*
!.env.example
.norma/config.local.json
*.pem
*.key

# Sistema operativo
.DS_Store
Thumbs.db
desktop.ini

# Editores
.idea/
.vscode/
*.swp
*.swo

# Artefactos de ejecucion
*.log
"""

_GITATTRIBUTES = """\
* text=auto

*.py text eol=lf
*.md text eol=lf
*.json text eol=lf
*.toml text eol=lf
*.yml text eol=lf
*.yaml text eol=lf
*.txt text eol=lf
*.ps1 text eol=crlf
*.cmd text eol=crlf
*.bat text eol=crlf
"""

_EDITORCONFIG = """\
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true

[*.{ps1,cmd,bat}]
end_of_line = crlf

[*.md]
trim_trailing_whitespace = false
"""

_PR_TEMPLATE = """\
## Descripcion

<!-- Que problema resuelve este cambio y como. -->

## Checklist

- [ ] He leido `CONTRIBUTING.md`.
- [ ] Mis commits incluyen la firma DCO (`git commit -s` produce `Signed-off-by`).
- [ ] He ejecutado las auditorias de `norma` localmente.
- [ ] He actualizado `CHANGELOG.md` y la documentacion cuando procede.
- [ ] No incluyo secretos, credenciales ni datos personales.
- [ ] Acepto que la contribucion se licencie bajo la licencia del proyecto.

## Verificacion

<!-- Comandos ejecutados y resultado. -->
"""

_WORKFLOW = """\
name: Verificar

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  verificar:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v5
        with:
          fetch-depth: 0

      - name: Configurar Python
        uses: actions/setup-python@v6
        with:
          python-version: "3.12"

      - name: Instalar norma
        run: python -m pip install "git+https://github.com/Ydalgo/Norma.git#subdirectory=NORMA"

      - name: Auditar documentacion
        run: norma --modo vibecoding auditar documentacion --repo .

      - name: Auditar seguridad
        run: norma --modo vibecoding auditar seguridad --repo .

      # Patron de formatos sincronizado con norma/analyzers/security.py.
      # Se excluye tests/ (fixtures falsos de prueba revisados a proposito).
      - name: Escaneo basico de secretos
        run: |
          patron='(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,}|eyJ[A-Za-z0-9_-]{10,}\\.[A-Za-z0-9_-]{10,}|-----BEGIN (RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----)'
          if grep -rInE "$patron" --exclude-dir=.git --exclude-dir=__pycache__ --exclude-dir=tests .; then
            echo "Posible secreto detectado en el repositorio"
            exit 1
          fi
          echo "Sin secretos detectados"

      - name: Verificar DCO
        if: github.event_name == 'pull_request'
        run: |
          python scripts/verificar_dco.py \\
            --base "${{ github.event.pull_request.base.sha }}" \\
            --head "${{ github.event.pull_request.head.sha }}"
"""

_CONTRIBUTING = """\
# Contribuir a {proyecto}

Gracias por aportar. Este proyecto sigue el estandar NORMA.

## Licencia

Las contribuciones se aceptan bajo la licencia del proyecto (ver `LICENSE` y
`LICENSING.md`) y requieren la certificacion DCO. No se exige CLA.

## Firma DCO

Cada commit debe incluir:

```text
Signed-off-by: Nombre <correo>
```

```bash
git commit -s -m "Descripcion del cambio"
```

Si la olvidaste: `git commit --amend -s --no-edit` o `git rebase --signoff <base>`.

Antes de contribuir, comprueba el requisito del repositorio:

```bash
"<ruta-gtm>/lanzador.cmd" git contrib-check
```

Si detecta CLA en lugar de DCO, solo la persona fisica puede firmar el CLA;
un agente nunca firma un CLA en nombre de nadie.

## Verificacion antes de enviar

```bash
norma --modo vibecoding auditar documentacion --repo .
norma --modo vibecoding auditar seguridad --repo .
norma --modo vibecoding verificar --repo .
```

## Pull requests

- Un PR, un proposito.
- Commits firmados con DCO.
- CI en verde.
- Actualiza `CHANGELOG.md` y la documentacion cuando proceda.
- No mezcles cambios de formato con cambios funcionales.

## Seguridad

No publiques vulnerabilidades en incidencias abiertas; usa el aviso privado de
seguridad de GitHub o contacta con el autor.
"""


def _archivos(repo: Path, proyecto: str) -> dict:
    return {
        ".gitignore": _GITIGNORE,
        ".gitattributes": _GITATTRIBUTES,
        ".editorconfig": _EDITORCONFIG,
        ".github/PULL_REQUEST_TEMPLATE.md": _PR_TEMPLATE,
        ".github/workflows/verificar.yml": _WORKFLOW,
        "CONTRIBUTING.md": _CONTRIBUTING.format(proyecto=proyecto),
    }


def _leer_config(root: Path) -> dict:
    ruta = root / ".norma" / "config.json"
    if ruta.exists():
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _guardar_config(root: Path, datos: dict) -> Path:
    capa = root / ".norma"
    capa.mkdir(parents=True, exist_ok=True)
    ruta = capa / "config.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta


def _error(identificador: str, referencia: str, detalle: str) -> dict:
    return build_result(
        tipo=TIPO,
        estado="error",
        resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
        incidencias=[
            {
                "identificador": identificador,
                "tipo": TIPO,
                "severidad": "error",
                "referencia": referencia,
                "detalle": detalle,
            }
        ],
        evidencia="estructura",
    )


def aplicar_estructura(repo: str = ".", force: bool = False) -> dict:
    root = Path(repo).resolve()
    if not root.is_dir():
        return _error("EST-001", str(root), "repositorio no encontrado")

    config = _leer_config(root)
    proyecto = config.get("proyecto") or root.name

    archivos = _archivos(root, proyecto)
    archivos["DCO"] = (PLANTILLAS / "DCO").read_text(encoding="utf-8")
    archivos["scripts/verificar_dco.py"] = (PLANTILLAS / "verificar_dco.py").read_text(encoding="utf-8")

    creados = []
    omitidos = []
    for destino, contenido in sorted(archivos.items()):
        ruta = root / destino
        if ruta.exists() and not force:
            omitidos.append(destino)
            continue
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(contenido, encoding="utf-8", newline="\n")
        creados.append(destino)

    config.setdefault("estructura", {})
    config["estructura"].update(
        {"nivel": "basica", "aplicada": date.today().isoformat()}
    )
    ruta_config = _guardar_config(root, config)

    total = len(archivos) + 1
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={
            "verificados": total,
            "superados": len(creados) + 1,
            "fallidos": 0,
            "advertencias": len(omitidos),
        },
        incidencias=[
            {
                "identificador": f"EST-{i + 2:03d}",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": nombre,
                "detalle": "ya existia y se ha conservado (usa --force para sobrescribir)",
            }
            for i, nombre in enumerate(omitidos)
        ],
        evidencia=json.dumps(
            {"nivel": "basica", "creados": creados, "omitidos": omitidos, "config": str(ruta_config)},
            ensure_ascii=False,
        ),
    )
