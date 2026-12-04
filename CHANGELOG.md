# Changelog

Todas las modificaciones relevantes de NORMA se registran en este documento.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/)
y el proyecto usa versionado semantico.

## [Unreleased]

### Cambiado

- Roadmap actualizado con las fases 2.1 (coherencia y pruebas), 3 (adopcion) y 4 (consolidacion).

## [0.1.0] - 2026-12-04

### Anadido

- Estandar universal de documentacion y desarrollo en cuatro niveles:
  universales, tecnologias, procedimientos y verificacion.
- `AGENTS.md` como router de normas con carga selectiva e `INDICE.md` como catalogo.
- Sistema Integral de Verificacion y Pruebas (`SIVP.md`), baterias y criterios de aceptacion.
- Herramienta `norma` en Python con 13 comandos y esquema de salida determinista v1.
- Servidor MCP (stdio) con las mismas operaciones para agentes como Codex y Antigravity.
- Capa de personalizacion por proyecto (`.norma/config.json`): glosario, estructuras y criterios.
- Medicion del ahorro de tokens por operacion.
- Auditoria de seguridad con correccion de path traversal, timeouts, robustez del MCP y `.gitignore`.
- Recomendacion de GitHub Token Manager para autenticar `git`/`gh` sin exponer credenciales.
- Integracion continua con auditorias de seguridad, documentacion y escaneo basico de secretos.

### Cambiado

- Denominacion del proyecto a NORMA (antes DEVTOOLS).
- `verificar` emite el tipo canonico `verificacion`.
- Enlaces externos ignorados por el auditor documental.

### Publicado

- Repositorio publico: <https://github.com/Ydalgo/Norma>
