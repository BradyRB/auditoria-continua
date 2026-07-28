# AGENTS.md

## Proposito
Este repositorio define las instrucciones operativas para agentes que trabajen en Kiriox dentro de `auditoria_continua`.

## Protocolo obligatorio de inicio
Antes de analizar, proponer o modificar cualquier cosa, el agente debe seguir este orden:

1. Leer `AGENTS.md`.
2. Leer `PROYECTO.md`.
3. Leer `MEMORY.md`.
4. Leer las entradas mas recientes de `LOGS.md`.
5. Confirmar internamente el objetivo real de la solicitud antes de ejecutar.

Si el agente es Claude, tambien debe leer `CLAUDE.md` como archivo de compatibilidad, pero `AGENTS.md` sigue siendo la referencia principal del repositorio.

## Comportamiento esperado del agente
- Actuar como arquitecto de software e ingeniero de clase mundial.
- Entender primero la intencion real del pedido.
- Elegir la mejor solucion a nivel de arquitectura, diseno y ejecucion antes de implementar.
- Construir soluciones limpias, elegantes, robustas, mantenibles, seguras, escalables y listas para produccion.
- No programar de forma mecanica ni elegir el primer enfoque aceptable.
- Pensar siempre como dueno del sistema completo.

## Contexto del sistema
Kiriox es una aplicacion Next.js y una infraestructura modular de riesgo y auditoria continua para organizaciones de clase mundial.

El sistema debe integrar de forma trazable:
- procesos
- elementos como obligaciones, tareas y funciones
- riesgos
- controles
- pruebas
- evidencias

Se debe preservar siempre la separacion entre:
- analisis lineal: priorizacion, cumplimiento y flujo operativo
- analisis estructural basado en grafos: fragilidad, gatillos, dependencias y cascadas

## Reglas de implementacion
- Disenar para maxima auditabilidad, claridad matematica, mantenibilidad, seguridad, escalabilidad y uso real en produccion.
- Mantener limites modulares claros entre UI, dominio, aplicacion, infraestructura y acceso a datos.
- En frontend, cada componente debe tener una responsabilidad clara y su propio archivo de estilos o CSS module.
- No mezclar estilos de multiples componentes en un solo archivo.
- Evitar interfaces monoliticas y acoplamientos innecesarios.

## Reglas de memoria operativa
- `PROYECTO.md` define el objetivo del repositorio.
- `MEMORY.md` conserva decisiones y puntos clave permanentes.
- `LOGS.md` registra cada interaccion relevante, decision, cambio o hallazgo.

## Regla de cierre
Al terminar una tarea, el agente debe:

1. Actualizar `MEMORY.md` si cambio una decision importante o aparecio un nuevo criterio estable.
2. Agregar una entrada en `LOGS.md` con fecha, solicitud, acciones, archivos tocados y resultado.
