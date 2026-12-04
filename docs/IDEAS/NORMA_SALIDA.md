# Norma - Estandar de salida determinista

## Proposito
Fijar el contrato de salida que DevTools entrega al agente para que las
decisiones posteriores sean automatizables y predecibles.

## Schema version 1

{
  "version": 1,
  "tipo": "cambios|pruebas|documentacion|seguridad|diagnostico",
  "estado": "ok|incidencias|error",
  "resumen": {
    "verificados": 0,
    "superados": 0,
    "fallidos": 0,
    "advertencias": 0
  },
  "incidencias": [
    {
      "identificador": "TST-034",
      "tipo": "prueba",
      "severidad": "error",
      "referencia": "src/usuarios.py",
      "detalle": "error de validacion"
    }
  ],
  "evidencia": "ruta/al/informe"
}

## Reglas

- El schema es identico en toda salida de verificacion.
- El agente recibe unicamente el JSON minimo.
- El informe completo se guarda en archivo y se referencia.
- Fases posteriores para humano pueden ampliar sin romper el contrato.

## Documentos relacionados

- [../../SIVP.md](../../SIVP.md)
- [../../VERIFICACION/baterias.md](../../VERIFICACION/baterias.md)