# Norma - Diseno de memoria de runs

## Proposito
Disenar el registro de ejecuciones para dejar memoria de prompts, acciones y resultados.

## Registro de run (version 1)

{
  "run_id": "uuid",
  "timestamp": "ISO-8601",
  "proyecto": "string",
  "rama": "string",
  "prompt": "string",
  "contexto": "string",
  "acciones": ["string"],
  "resultado": { "schema": "salida determinista" },
  "estado": "ok|incidencias|error"
}

## Politica de retencion

- Basica: retencion por proyecto y rama.
- Configurable: ultimos N runs.
- Exportacion separada de borrado.

## Exportacion

- Formato JSON o Markdown.

## Documentos relacionados

- [../../SIVP.md](../../SIVP.md)
- [../../CHECKLIST.md](../../CHECKLIST.md)