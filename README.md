# Puerta de fusión de skills — inesIA

Una versión nueva de una skill solo sustituye a la antigua si gana en
duelo sobre el mismo examen, sin regresiones críticas, con vetado
previo formal (BLOQUEAR / REVISAR / INCOMPLETO / PASA, huecos de
cobertura declarados) y ensayo de vuelta atrás.

Skill propia de inesIA (https://inesia.cloud), texto y código propios en
español de España, licencia MIT. Ideas adaptadas de
Jonnyhlkw/muse-skill-fusion (MIT) y, el 2026-12-30, del vetado previo de
`check-skills` en https://github.com/openai/plugins (licencia
propietaria: solo la idea, nada copiado ni instalado).

Uso: `python3 puerta_fusion.py --antigua <carpeta> --nueva <carpeta> --duelo duelo.json`
SIN PUNTUAR hasta usarla de verdad; veredicto de Jose pendiente.
