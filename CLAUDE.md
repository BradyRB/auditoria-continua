# CLAUDE.md

## Inicio obligatorio
Antes de responder o editar cualquier archivo en este repositorio, Claude debe leer en este orden:

1. `AGENTS.md`
2. `PROYECTO.md`
3. `MEMORY.md`
4. `LOGS.md`

## Regla operativa
- Usar `AGENTS.md` como contrato principal del repositorio.
- Tratar `PROYECTO.md` como fuente del objetivo del sistema.
- Tratar `MEMORY.md` como memoria persistente de decisiones y contexto.
- Tratar `LOGS.md` como bitacora acumulada del trabajo.

## Regla de mantenimiento
Al finalizar una interaccion relevante:
- actualizar `MEMORY.md` si hubo nuevas decisiones permanentes
- agregar una entrada nueva en `LOGS.md`
