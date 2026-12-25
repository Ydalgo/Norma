---
name: norma
description: Obliga a usar NORMA antes de modificar, verificar o entregar cambios en cualquier proyecto.
---

<!-- norma-version: {{VERSION}} -->
# Uso obligatorio de NORMA

NORMA es de uso obligatorio en cualquier proyecto y debe aplicarse antes de
editar codigo, ejecutar pruebas, crear commits o entregar cambios.

1. **Antes de intervenir**: ejecuta `norma contexto` y respeta las
   `normas_relevantes`, las decisiones aplicables y el `nivel_sugerido`.
2. **Antes de entregar**: ejecuta `norma verificar`, `norma auditar documentacion`
   y `norma auditar seguridad` (o la bateria de entrega correspondiente).
3. **Sin atajos**: no debilites controles, no ocultes fallos y no declares
   verificaciones no ejecutadas. Corrige los fallos en lugar de silenciarlos.
4. **Idioma y trazabilidad**: comunica y documenta en el idioma efectivo del
   proyecto, manteniendo coherencia entre codigo, pruebas y documentacion.
5. **Ecosistema**: para ahorro de tokens usa `gt`; para Git/GitHub autenticado
   usa `gtm`; no dupliques credenciales ni logica entre herramientas.
6. **Si `norma` no esta disponible**: instalalo con
   `python -m pip install -e <ruta-a-Norma>` o ejecuta
   `gt update --install-missing`. Nunca omitas la verificacion normativa.
