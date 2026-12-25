# Rehabot kids

Robot móvil asistencial de acompañamiento y estimulación cognitiva para niños con TEA, basado en **TurtleBot 4** y **ROS 2** (integrado en el workspace **Pixi** `rsocial` según `rodperex/rsocial`).

## Colectivo y entorno principal

* Niños y niñas con Trastorno del Espectro Autista (TEA) en entornos de atención temprana o centros de rehabilitación/terapia infantil, con participación y supervisión de terapeutas y familias, respetando siempre su autonomía y sensibilidades.

## Escenario de uso

> Un robot que guía actividades modulares y estructuradas de estimulación cognitiva y comunicación para niños y niñas con TEA en un centro de atención temprana o terapia infantil, con el fin de favorecer su participación, anticipación y aprendizaje de forma adaptada y complementaria al trabajo profesional.

### Escenario paso a paso

1. El robot espera en la zona de actividad o sala y detecta la presencia del niño/a de forma segura y no invasiva.
2. Se aproxima a una distancia prudente, saluda con un lenguaje claro y amable y comprueba si quiere participar (respetando siempre si dice que no o pide pausa).
3. Presenta un módulo o sección breve (por ejemplo, secuenciación de una rutina cotidiana o asociación/elección sencilla), explicando el paso con frases cortas y apoyos visuales.
4. Espera la respuesta con un tiempo adaptado, ofrece pista o reformula si hay dificultad o no responde, y da refuerzo positivo.
5. Al completar el bloque o si el niño/a desea parar o descansar, cierra de forma predecible y registra el resultado básico para el profesional.

## Alcance: demo vs. diseño vs. fuera del núcleo

* **En la demo (alcance reducido y viable):** una misión completa coordinada con un único módulo o ejercicio corto (p. ej., secuencia sencilla o interacción guiada), detección/aproximación básica y registro sencillo de la sesión, dejando parte del entorno o flujo simplificado o simulado según lo que permita el tiempo y el hardware.
* **En el diseño conceptual (sistema completo):** estructura modular con varias secciones o actividades cognitivas y de comunicación, personalización de perfiles, dificultad y tiempos, criterios éticos y de accesibilidad para TEA, y plan de evaluación.
* **Fuera del núcleo (o trabajo futuro):** rehabilitación física de repeticiones o movimientos complejos y cualquier función clínica o diagnóstica.

## Documentación

* [`docs/README_fase1_contexto.md`](docs/README_fase1_contexto.md) - Fase 1: contexto social o clínico.
* [`pruebas_carmina/`](pruebas_carmina/) - Paquete inicial de pruebas.
