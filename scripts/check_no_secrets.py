#!/usr/bin/env python3
"""
scripts/check_no_secrets.py
Escaneo de secretos en el árbol de trabajo y en el historial de un repositorio.

Uso:
    python scripts/check_no_secrets.py [ruta_del_repo]

Debe dar 0 coincidencias antes de publicar un repositorio.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

PATRONES = [
    (r"gsk_[A-Za-z0-9]{20,}", "clave de Groq"),
    (r"sk-[0-9a-f]{32}", "clave de DeepSeek/OpenAI"),
    (r"ghp_[A-Za-z0-9]{30,}", "token de GitHub"),
    (r"gho_[A-Za-z0-9]{30,}", "token de GitHub OAuth"),
    (r"github_pat_[A-Za-z0-9_]{30,}", "fine-grained token de GitHub"),
    (r"AIza[0-9A-Za-z_-]{30,}", "clave de Google API"),
    (r"xox[baprs]-[A-Za-z0-9-]{10,}", "token de Slack"),
    (r"AKIA[0-9A-Z]{16}", "clave de AWS"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "clave privada"),
    (r"/home/[a-z]+/", "ruta absoluta personal"),
    (r"\b192\.168\.\d{1,3}\.\d{1,3}\b", "IP privada"),
    (r"[A-Za-z0-9._%+-]+@ucuenca\.edu\.ec", "email institucional"),
    (r"[A-Za-z0-9._%+-]+@gmail\.com", "email personal"),
    (r"dbms-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
     "identificador de instancia Neo4j"),
]

# Valores de credenciales que solo son aceptables como placeholder
PLACEHOLDERS = {
    "password", "changeme", "example", "your_password_here", "<password>",
    "airflow", "admin", "", "secret", "CHANGE_ME",
}


def escanear_archivos(repo: Path):
    """Escanea los ficheros del árbol de trabajo."""
    hallazgos = []
    for path in repo.rglob("*"):
        if not path.is_file():
            continue
        if ".git/" in str(path.relative_to(repo)):
            continue
        if path.suffix in {".png", ".jpg", ".jpeg", ".pdf", ".xlsx", ".zip",
                           ".gz", ".ico", ".woff", ".woff2", ".ttf"}:
            continue
        try:
            texto = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for patron, descripcion in PATRONES:
            for m in re.finditer(patron, texto):
                valor = m.group(0)
                if valor.lower() in PLACEHOLDERS:
                    continue
                # el email institucional del autor es público y está en el paper
                if descripcion == "email institucional" and "jorge.buelvas" in valor:
                    continue
                rel = path.relative_to(repo)
                linea = texto[: m.start()].count("\n") + 1
                hallazgos.append((str(rel), linea, descripcion, valor))
    return hallazgos


def escanear_historial(repo: Path):
    """Escanea todos los blobs del historial de git."""
    hallazgos = []
    try:
        commits = subprocess.run(
            ["git", "-C", str(repo), "rev-list", "--all"],
            capture_output=True, text=True, check=True).stdout.split()
    except subprocess.CalledProcessError:
        return [("<historial>", 0, "no se pudo leer el historial", "")]

    vistos = set()
    for commit in commits:
        try:
            archivos = subprocess.run(
                ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", commit],
                capture_output=True, text=True, check=True).stdout.splitlines()
        except subprocess.CalledProcessError:
            continue

        for archivo in archivos:
            clave = (commit, archivo)
            if clave in vistos:
                continue
            vistos.add(clave)
            if archivo.endswith((".png", ".jpg", ".pdf", ".xlsx", ".zip", ".gz")):
                continue
            try:
                blob = subprocess.run(
                    ["git", "-C", str(repo), "show", f"{commit}:{archivo}"],
                    capture_output=True, check=True).stdout.decode(
                        "utf-8", errors="ignore")
            except subprocess.CalledProcessError:
                continue
            for patron, descripcion in PATRONES:
                for m in re.finditer(patron, blob):
                    valor = m.group(0)
                    if valor.lower() in PLACEHOLDERS:
                        continue
                    if descripcion == "email institucional" and "jorge.buelvas" in valor:
                        continue
                    hallazgos.append((f"{archivo}@{commit[:8]}", 0, descripcion, valor))
    return hallazgos


def main():
    repo = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    if not (repo / ".git").exists():
        print(f"✗ {repo} no es un repositorio de git")
        return 2

    print(f"Escaneando {repo}")
    print("=" * 70)

    archivos = escanear_archivos(repo)
    historial = escanear_historial(repo)

    for etiqueta, lista in (("ÁRBOL DE TRABAJO", archivos), ("HISTORIAL DE GIT", historial)):
        print(f"\n{etiqueta}: {len(lista)} hallazgo(s)")
        for ruta, linea, descripcion, valor in lista[:40]:
            where = f"{ruta}:{linea}" if linea else ruta
            shown = valor[:12] + "..." if len(valor) > 12 else valor
            print(f"  ✗ {where}")
            print(f"      {descripcion}: {shown}")
        if len(lista) > 40:
            print(f"  ... y {len(lista) - 40} más")

    total = len(archivos) + len(historial)
    print("\n" + "=" * 70)
    if total == 0:
        print("✓ Sin secretos ni datos personales detectados.")
        return 0
    print(f"✗ {total} hallazgo(s). Corrige antes de publicar.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
