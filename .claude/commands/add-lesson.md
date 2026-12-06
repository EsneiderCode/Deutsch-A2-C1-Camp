Crea una lección nueva en /content siguiendo CLAUDE.md. Tema: $ARGUMENTS

1. Elige el módulo (o crea `content/modules/<id>/module.yaml` y añádelo a `content/roadmap.yaml`).
2. Crea `lessons/<id>/` con `lesson.yaml`, `grammar.md` y `cheatsheet.md`.
3. `grammar.md`: explicación desde cero en español, tablas, ejemplos en alemán, sección «Trampas típicas de hispanohablantes» y un ejemplo de la vida real en Alemania (trabajo, Bürgeramt, médico, vivienda).
4. `lesson.yaml`: `skills` (para el diagnóstico), ≥ 12 ejercicios mezclando `gap`, `choice`, `order` y `transform`; cada uno con `explanation`. ≥ 8 tarjetas (sustantivos SIEMPRE con gender y plural; verbos con praeteritum, partizip2, auxiliary y preposición si la rige). ≥ 5 Redemittel.
5. Regla de calidad: cada enunciado se entiende a la primera y, si puede ser ambiguo, incluye un ejemplo o una pista.
6. Ejecuta `make validate` y `make test` y corrige hasta que pasen.
