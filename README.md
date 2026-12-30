# Puerta de fusión de skills — inesIA

Una versión nueva de una skill solo sustituye a la antigua si gana en
duelo sobre el mismo examen, sin regresiones críticas, con criterios
prerregistrados, vetado de secretos e inyecciones y ensayo de vuelta
atrás. Si empata o pierde, se queda la antigua.

Adaptación propia de inesIA (https://inesia.cloud) de la idea de
[Jonnyhlkw/muse-skill-fusion](https://github.com/Jonnyhlkw/muse-skill-fusion)
(MIT), con texto y código propios en español de España. Nada del
original instalado ni copiado.

## Uso

```
python3 puerta_fusion.py --antigua <carpeta> --nueva <carpeta> \
  --duelo duelo.json --umbral 0.05 --salida informe.json
```

`duelo.json`: lista de pares `{tarea, antigua, nueva, critica}` con las
puntuaciones de ambas versiones en las mismas tareas. Salida: veredicto
`sustituir` / `no-sustituir` con la evidencia de cada puerta. Solo
biblioteca estándar de Python, coste 0 €.

El procedimiento completo (8 pasos) está en `SKILL.md`.

## Licencia

MIT. Atribución de la idea: Jonnyhlkw/muse-skill-fusion (MIT).
