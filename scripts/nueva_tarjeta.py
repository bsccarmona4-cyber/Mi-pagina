#!/usr/bin/env python3
"""Crea tarjetas nuevas: optimiza foto y audio, genera el código, actualiza cards.json y hace el QR.

Uso (una tarjeta):
  .venv/bin/python scripts/nueva_tarjeta.py --foto ~/Downloads/foto.jpeg --audio ~/Downloads/audio.ogg \
      --tema amor --mensaje "Para ti, con todo mi cariño"

Uso (lote): una carpeta con pares que se llaman igual, por ejemplo 1.jpeg + 1.ogg, 2.jpg + 2.ogg ...
  .venv/bin/python scripts/nueva_tarjeta.py --lote ~/Downloads/dijes --tema amor

Temas: amor | cumple | gracias | bebe | recuerdo. El mensaje y el tema se pueden cambiar después en cards.json.
"""
import argparse, json, secrets, subprocess, sys
from pathlib import Path

import segno

REPO = Path(__file__).resolve().parent.parent
BASE_URL = "https://bsccarmona4-cyber.github.io/Mi-pagina/"
ALFABETO = "abcdefghjkmnpqrstuvwxyz23456789"   # sin i, l, o, 0, 1 (se confunden)
TEMAS = {"amor", "cumple", "gracias", "bebe", "recuerdo"}
EXT_FOTO = {".jpg", ".jpeg", ".png", ".webp", ".heic"}
EXT_AUDIO = {".ogg", ".opus", ".m4a", ".mp3", ".aac", ".wav"}
MENSAJE = "Para ti, con todo mi cariño"


def ffmpeg(*args):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg falló: {r.stderr.strip()}")


def nuevo_codigo(existentes):
    while True:
        c = "".join(secrets.choice(ALFABETO) for _ in range(8))
        if c not in existentes:
            return c


def crear(foto: Path, audio: Path, tema: str, mensaje: str, db: dict) -> str:
    codigo = nuevo_codigo(db)
    carpeta = REPO / "cards" / codigo
    carpeta.mkdir(parents=True)
    # Foto: máximo 1280 px por lado, JPEG ligero
    ffmpeg("-i", str(foto), "-vf",
           "scale='min(1280,iw)':'min(1280,ih)':force_original_aspect_ratio=decrease",
           "-q:v", "4", str(carpeta / "foto.jpg"))
    # Audio: AAC (.m4a) para que suene también en iPhone
    ffmpeg("-i", str(audio), "-vn", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
           str(carpeta / "audio.m4a"))
    db[codigo] = {"tema": tema, "foto": f"cards/{codigo}/foto.jpg",
                  "audio": f"cards/{codigo}/audio.m4a", "mensaje": mensaje}
    qr = segno.make(f"{BASE_URL}?c={codigo}", error="q")
    (REPO / "qr").mkdir(exist_ok=True)
    qr.save(str(REPO / "qr" / f"{codigo}.svg"), scale=10, border=4)
    qr.save(str(REPO / "qr" / f"{codigo}.png"), scale=24, border=4)
    print(f"{codigo}  {tema:8}  {foto.name}  +  {audio.name}\n          {BASE_URL}?c={codigo}")
    return codigo


def pares_de_lote(carpeta: Path):
    fotos = {p.stem: p for p in carpeta.iterdir() if p.suffix.lower() in EXT_FOTO}
    audios = {p.stem: p for p in carpeta.iterdir() if p.suffix.lower() in EXT_AUDIO}
    sueltos = sorted(set(fotos) ^ set(audios))
    if sueltos:
        sys.exit(f"Estos archivos no tienen pareja (foto y audio deben llamarse igual): {', '.join(sueltos)}")
    clave = lambda s: (0, int(s)) if s.isdigit() else (1, s)
    return [(fotos[s], audios[s]) for s in sorted(fotos, key=clave)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--foto", type=Path)
    ap.add_argument("--audio", type=Path)
    ap.add_argument("--lote", type=Path, help="carpeta con pares foto+audio del mismo nombre")
    ap.add_argument("--tema", default="amor", choices=sorted(TEMAS))
    ap.add_argument("--mensaje", default=MENSAJE)
    a = ap.parse_args()

    if a.lote:
        pares = pares_de_lote(a.lote.expanduser())
    elif a.foto and a.audio:
        pares = [(a.foto.expanduser(), a.audio.expanduser())]
    else:
        ap.error("usa --foto y --audio, o --lote CARPETA")
    for f, au in pares:
        if not f.exists() or not au.exists():
            sys.exit(f"No encuentro: {f if not f.exists() else au}")

    ruta_db = REPO / "cards.json"
    db = json.loads(ruta_db.read_text(encoding="utf-8")) if ruta_db.exists() else {}
    for f, au in pares:
        crear(f, au, a.tema, a.mensaje, db)
    ruta_db.write_text(json.dumps(db, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nListo: {len(pares)} tarjeta(s). QR en qr/<código>.png y .svg")


if __name__ == "__main__":
    main()
