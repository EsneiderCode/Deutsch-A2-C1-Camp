Añade ejercicios a una lección existente. Petición: $ARGUMENTS

- Lee la lección (`lesson.yaml` + `grammar.md`) y añade ejercicios nuevos sin repetir frases.
- Tipos: `gap` (un `___` por hueco y una lista de respuestas por hueco), `choice` (con `option_feedback` para los distractores típicos), `order` (tokens = bloques exactos que forman la solución; verbo en posición 2, subordinadas con verbo al final, separables, TeKaMoLo) y `transform` (Präsens → Perfekt, activa → pasiva…).
- Cada ejercicio: enunciado que se entiende a la primera + `explanation` en español que diga la regla.
- `make validate && make test`.
