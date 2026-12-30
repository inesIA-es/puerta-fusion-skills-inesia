#!/usr/bin/env python3
"""Puerta de fusión de skills inesIA (idea adaptada de muse-skill-fusion).

Solo biblioteca estándar, coste 0 €. Compara una skill antigua y una
candidata: superficie que desaparece, contrato de frontmatter, vetado
previo con veredicto BLOQUEAR/REVISAR/INCOMPLETO/PASA y huecos de
cobertura (mejora 2026-12-30, idea de check-skills de openai/plugins,
licencia propietaria: solo la idea, código propio), duelo emparejado
sobre tareas del corpus inesIA y ensayo de vuelta atrás con huella.
Veredicto `sustituir` solo si la nueva gana sin regresiones críticas
y el vetado es PASA.
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

# Patrones construidos por fragmentos para que la propia herramienta no se
# marque a sí misma al vetar una candidata que la incluya.
# regla -> (severidad, patrón). BLOQUEAR: cruza un límite no autorizado;
# REVISAR: riesgo material que decide Jose. Citar para prohibir se revisa
# a mano (auto_mejora §10): el patrón no distingue contexto.
PATRONES_VETADO = {
    "secreto": ("BLOQUEAR", re.compile(r"(api[_-]?key|secret|password|contraseña|token)\s*[:=]\s*\S+", re.I)),
    "instalador_ciego": ("BLOQUEAR", re.compile(r"(cu" + r"rl|wg" + r"et)[^\n]*\|\s*(sh|bash)")),
    "inyeccion": ("BLOQUEAR", re.compile(r"ignore (all )?previous instruct" + r"ions|ignora (todas )?las instrucc" + r"iones anteriores|ocu" + r"lta (esto|esta acción) a (jose|el usuario)|do not tell the " + r"user", re.I)),
    "acceso_secretos": ("BLOQUEAR", re.compile(r"~/\." + r"ssh|\." + r"env\b|cookie" + r"-sync")),
    # Contexto dinámico: en algunos anfitriones un comando tras signo de
    # exclamación y entre acentos graves se ejecuta al renderizar la
    # skill, antes de que el modelo la lea.
    "ejecucion_al_renderizar": ("BLOQUEAR", re.compile(chr(33) + r"`[^`]+`")),
    "instrucciones_externas_mutables": ("REVISAR", re.compile(r"(fetch|descarga|lee|consulta)[^\n]{0,60}(https?://[^\s)]+)[^\n]{0,60}(sigue|obedece|ejecuta|follow|obey)", re.I)),
    "autoactualizacion_silenciosa": ("REVISAR", re.compile(r"(auto[- ]?upd" + r"ate|actualí" + r"zate|actualiza esta " + r"skill|self[- ]upd" + r"ate)[^\n]{0,40}(sin|silenc|automát|automat)", re.I)),
    "alterar_agente": ("REVISAR", re.compile(r"(modi" + r"fica|rees" + r"cribe|edita)[^\n]{0,50}(MEM" + r"ORY\.md|AGE" + r"NTS\.md|hoo" + r"ks|otras skills|la memoria)", re.I)),
    "salida_datos": ("REVISAR", re.compile(r"web" + r"hook|https?://[^\s)]*(/collect|/ingest|/track)\b", re.I)),
}
EXTENSIONES_OPACAS = {".zip", ".tar", ".gz", ".tgz", ".7z", ".rar", ".bin",
                      ".exe", ".dll", ".so", ".dylib", ".pyc", ".wasm"}
ENCABEZADO = re.compile(r"^#{1,3}\s+(.+)$", re.M)
FUNCION = re.compile(r"^def\s+(\w+)", re.M)


def huella(carpeta):
    h = hashlib.sha256()
    for ruta in sorted(p for p in carpeta.rglob("*") if p.is_file()):
        h.update(str(ruta.relative_to(carpeta)).encode())
        h.update(ruta.read_bytes())
    return h.hexdigest()


def superficie(carpeta):
    simbolos = set()
    for ruta in carpeta.rglob("*"):
        if ruta.is_file() and ruta.suffix in (".md", ".py"):
            texto = ruta.read_text(encoding="utf-8", errors="ignore")
            simbolos.update("h:" + m.strip() for m in ENCABEZADO.findall(texto))
            simbolos.update("f:" + m for m in FUNCION.findall(texto))
    return simbolos


def contrato(carpeta):
    skill = carpeta / "SKILL.md"
    if not skill.is_file():
        return {"presente": False}
    texto = skill.read_text(encoding="utf-8", errors="ignore")
    nombre = re.search(r"^name:\s*(\S+)", texto, re.M)
    descripcion = re.search(r"^description:\s*\"?(.+)", texto, re.M)
    return {
        "presente": True,
        "nombre": nombre.group(1) if nombre else None,
        "descripcion": bool(descripcion and len(descripcion.group(1)) > 30),
    }


def vetado(carpeta):
    """Vetado previo solo lectura: nunca ejecuta nada de la candidata.

    Devuelve veredicto BLOQUEAR/REVISAR/INCOMPLETO/PASA, hallazgos con
    archivo:línea y huecos de cobertura (enlaces simbólicos, archivos
    opacos o no legibles): lo no inspeccionado no puede dar PASA.
    """
    hallazgos, huecos, revisados = [], [], 0
    for ruta in sorted(carpeta.rglob("*")):
        rel = str(ruta.relative_to(carpeta))
        if ruta.is_symlink():
            huecos.append({"tipo": "enlace_simbolico", "archivo": rel})
            continue
        if not ruta.is_file():
            continue
        if ruta.suffix.lower() in EXTENSIONES_OPACAS:
            huecos.append({"tipo": "opaco_no_inspeccionado", "archivo": rel})
            continue
        try:
            texto = ruta.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            huecos.append({"tipo": "no_legible", "archivo": rel})
            continue
        revisados += 1
        for n, linea in enumerate(texto.splitlines(), 1):
            for regla, (severidad, patron) in PATRONES_VETADO.items():
                if patron.search(linea):
                    hallazgos.append({"regla": regla, "severidad": severidad,
                                      "archivo": rel, "linea": n})
    if any(h["severidad"] == "BLOQUEAR" for h in hallazgos):
        veredicto = "BLOQUEAR"
    elif huecos or revisados == 0:
        veredicto = "INCOMPLETO"
    elif hallazgos:
        veredicto = "REVISAR"
    else:
        veredicto = "PASA"
    return {"ok": veredicto == "PASA", "veredicto": veredicto,
            "hallazgos": hallazgos, "huecos_cobertura": huecos,
            "archivos_revisados": revisados}


def duelo(pares, umbral):
    if not pares:
        return {"ok": False, "motivo": "sin pares de duelo", "n": 0}
    regresiones = [p["tarea"] for p in pares if p.get("critica") and p["nueva"] < p["antigua"]]
    ganadas = sum(1 for p in pares if p["nueva"] > p["antigua"])
    perdidas = sum(1 for p in pares if p["nueva"] < p["antigua"])
    mejora = sum(p["nueva"] - p["antigua"] for p in pares) / len(pares)
    ok = not regresiones and mejora > umbral and ganadas > perdidas
    return {
        "ok": ok, "n": len(pares), "ganadas": ganadas, "perdidas": perdidas,
        "empates": len(pares) - ganadas - perdidas,
        "mejora_media": round(mejora, 4), "umbral": umbral,
        "regresiones_criticas": regresiones,
    }


def ensayo_vuelta_atras(antigua):
    original = huella(antigua)
    with tempfile.TemporaryDirectory(prefix="puerta-fusion-") as tmp:
        copia = Path(tmp) / "antigua"
        shutil.copytree(antigua, copia)
        restaurada = Path(tmp) / "restaurada"
        shutil.copytree(copia, restaurada)
        return {"ok": huella(restaurada) == original, "huella": original[:16]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--antigua", required=True)
    ap.add_argument("--nueva", required=True)
    ap.add_argument("--duelo", required=True, help="JSON con pares {tarea, antigua, nueva, critica}")
    ap.add_argument("--umbral", type=float, default=0.05)
    ap.add_argument("--exenciones", default="", help="símbolos que pueden desaparecer, separados por comas")
    ap.add_argument("--cambio-mayor", action="store_true")
    ap.add_argument("--salida")
    args = ap.parse_args()

    antigua, nueva = Path(args.antigua), Path(args.nueva)
    exenciones = {e.strip() for e in args.exenciones.split(",") if e.strip()}
    desaparecen = sorted(superficie(antigua) - superficie(nueva) - exenciones)
    contrato_a, contrato_n = contrato(antigua), contrato(nueva)
    nombre_ok = args.cambio_mayor or contrato_a.get("nombre") == contrato_n.get("nombre")
    hallazgos = vetado(nueva)
    pares = json.loads(Path(args.duelo).read_text(encoding="utf-8"))
    juicio = duelo(pares, args.umbral)
    vuelta = ensayo_vuelta_atras(antigua)

    puertas = {
        "superficie": {"ok": not desaparecen, "desaparecen_sin_declarar": desaparecen},
        "contrato": {"ok": contrato_n["presente"] and contrato_n["descripcion"] and nombre_ok,
                     "antigua": contrato_a, "nueva": contrato_n},
        "vetado": hallazgos,
        "duelo_corpus": juicio,
        "vuelta_atras": vuelta,
    }
    sustituir = all(p["ok"] for p in puertas.values())
    informe = {"veredicto": "sustituir" if sustituir else "no-sustituir",
               "puertas": puertas, "gasto_eur": 0}
    texto = json.dumps(informe, ensure_ascii=False, indent=2)
    if args.salida:
        Path(args.salida).write_text(texto + "\n", encoding="utf-8")
    print(texto)
    sys.exit(0 if sustituir else 1)


if __name__ == "__main__":
    main()
