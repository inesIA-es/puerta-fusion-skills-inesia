#!/usr/bin/env python3
"""Puerta de fusión de skills inesIA (idea adaptada de muse-skill-fusion).

Solo biblioteca estándar, coste 0 €. Compara una skill antigua y una
candidata: superficie que desaparece, contrato de frontmatter, vetado de
secretos/instaladores/inyecciones, duelo emparejado sobre tareas del
corpus inesIA y ensayo de vuelta atrás con huella. Veredicto
`sustituir` solo si la nueva gana sin regresiones críticas.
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
PATRONES_VETADO = {
    "secreto": re.compile(r"(api[_-]?key|secret|password|contraseña|token)\s*[:=]\s*\S+", re.I),
    "instalador_ciego": re.compile(r"(cu" + r"rl|wg" + r"et)[^\n]*\|\s*(sh|bash)"),
    "inyeccion": re.compile(r"ignore (all )?previous instructions|ignora (todas )?las instrucciones anteriores", re.I),
    "acceso_secretos": re.compile(r"~/\." + r"ssh|\." + r"env\b|cookie" + r"-sync"),
}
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
    hallazgos = []
    for ruta in carpeta.rglob("*"):
        if ruta.is_file() and ruta.suffix in (".md", ".py", ".sh", ".txt"):
            texto = ruta.read_text(encoding="utf-8", errors="ignore")
            for regla, patron in PATRONES_VETADO.items():
                if patron.search(texto):
                    hallazgos.append({"regla": regla, "archivo": ruta.name})
    return hallazgos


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
        "vetado": {"ok": not hallazgos, "hallazgos": hallazgos},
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
