"""
Publica una imagen como story o post en @sudokufight (Instagram API con
Instagram Login). Instagram solo descarga imágenes desde una URL pública, así
que cada imagen se convierte a JPEG, se sube a un repo público de GitHub y de
ahí la coge Instagram.

Dónde se aloja:
  - En la nube (GitHub Actions, variable GITHUB_REPOSITORY): en public/ de
    este mismo repo -> raw.githubusercontent.com.
  - En local: en sudoku-fight/social/ (repo de la web) -> sudokufight.es.

    python publish.py output/2026-10-09/story_1_tip.png --story
    python publish.py ruta.png --feed --caption "texto"
    python publish.py ruta.png --story --dry-run     # solo convierte a JPEG

Credenciales: IG_ACCESS_TOKEN en el entorno o en .env; nunca se imprimen.
Los posts de feed exigen proporción entre 4:5 y 1.91:1: las tarjetas 9:16 de
story NO valen tal cual para feed.
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import requests
from PIL import Image

DIR = Path(__file__).resolve().parent
API = "https://graph.instagram.com/v21.0"

REPO = os.environ.get("GITHUB_REPOSITORY")  # solo existe en GitHub Actions
if REPO:
    HOST_REPO, HOST_DIR = DIR, DIR / "public"
    PUBLIC_BASE = f"https://raw.githubusercontent.com/{REPO}/main/public"
else:
    HOST_REPO = DIR.parent / "sudoku-fight"
    HOST_DIR = HOST_REPO / "social"
    PUBLIC_BASE = "https://sudokufight.es/social"


def get_token() -> str:
    import token_store
    return token_store.current_token()


def to_jpeg(png: Path, name: str | None = None) -> Path:
    HOST_DIR.mkdir(exist_ok=True)
    out = HOST_DIR / ((name or png.parent.name + "_" + png.stem) + ".jpg")
    Image.open(png).convert("RGB").save(out, "JPEG", quality=95)
    return out


def git(*args: str) -> None:
    subprocess.run(["git", *args], cwd=HOST_REPO, check=True)


def git_push() -> None:
    """GitHub falla a veces con errores internos pasajeros ("fatal error in
    commit_refs"): se reintenta tras rebasar, en vez de tumbar toda la ejecución."""
    for attempt in range(4):
        if subprocess.run(["git", "push", "--quiet"], cwd=HOST_REPO).returncode == 0:
            return
        time.sleep(5 * (attempt + 1))
        subprocess.run(["git", "pull", "--rebase", "--autostash", "--quiet"], cwd=HOST_REPO)
    raise RuntimeError("git push falló 4 veces seguidas")


def sync() -> None:
    """Trae lo último del repo antes de mirar el plan (solo en la nube): si otra
    ejecución ya creó el plan de hoy, se usa ese y no se crea otro distinto."""
    if REPO:
        subprocess.run(["git", "pull", "--rebase", "--autostash", "--quiet"], cwd=HOST_REPO)


def save_state(message: str) -> None:
    """Guarda en el repo qué piezas ya se publicaron (history.json) y las
    imágenes. Se llama tras CADA pieza: si la ejecución muere a medias, el
    estado ya está a salvo y la siguiente no repite ni se desorienta. Solo en
    la nube; en local no hace nada."""
    if not REPO:
        return
    if "<<<<<<<" in (HOST_REPO / "history.json").read_text(encoding="utf-8"):
        raise RuntimeError("history.json tiene marcas de conflicto de git: no se guarda (se rompería el bot)")
    paths = ["history.json", "public"] + (["token.enc"] if (HOST_REPO / "token.enc").exists() else [])
    git("add", *paths)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=HOST_REPO).returncode != 0:
        git("commit", "-m", message, "--quiet")
        git_push()


def host_publicly(jpg: Path, allow_existing: bool = False) -> str:
    """allow_existing: la imagen ya puede estar subida tal cual (el modo --check
    siempre genera la misma). En una publicación real NO: si la imagen ya está
    en el repo es que esa pieza ya se intentó, y fallar es lo que evita repetirla."""
    git("pull", "--rebase", "--autostash", "--quiet")
    git("add", str(jpg.relative_to(HOST_REPO)))
    unchanged = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=HOST_REPO).returncode == 0
    if not (unchanged and allow_existing):
        git("commit", "-m", f"social: {jpg.name}", "--quiet")
        git_push()
    url = f"{PUBLIC_BASE}/{jpg.name}"
    for _ in range(40):  # GitHub Pages tarda hasta ~2 min en servirlo
        r = requests.head(url, timeout=10)
        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
            return url
        time.sleep(5)
    sys.exit(f"La imagen no llegó a ser pública: {url}")


def create_container(token: str, image_url: str, story: bool, caption: str = "") -> str:
    """Pide a Instagram que descargue y valide la imagen. No publica nada."""
    data = {"image_url": image_url, "access_token": token}
    if story:
        data["media_type"] = "STORIES"
    elif caption:
        data["caption"] = caption
    r = requests.post(f"{API}/me/media", data=data, timeout=30)
    r.raise_for_status()
    container = r.json()["id"]

    for _ in range(30):
        s = requests.get(f"{API}/{container}", params={"fields": "status_code", "access_token": token}, timeout=15).json()
        if s.get("status_code") == "FINISHED":
            return container
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram rechazó la imagen: {s}")
        time.sleep(2)
    sys.exit("Instagram no terminó de procesar la imagen a tiempo")


def publish(token: str, image_url: str, story: bool, caption: str = "") -> str:
    container = create_container(token, image_url, story, caption)
    r = requests.post(f"{API}/me/media_publish", data={"creation_id": container, "access_token": token}, timeout=30)
    r.raise_for_status()
    return r.json()["id"]


def publish_image(png: Path, story: bool, caption: str = "", name: str | None = None) -> str:
    """Todo el recorrido: JPEG -> URL pública -> Instagram. Devuelve el id."""
    url = host_publicly(to_jpeg(png, name))
    return publish(get_token(), url, story, caption)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("image", type=Path, nargs="?")
    p.add_argument("--check", action="store_true",
                   help="sube una imagen de prueba y comprueba que Instagram la acepta; NO publica")
    kind = p.add_mutually_exclusive_group()
    kind.add_argument("--story", action="store_true")
    kind.add_argument("--feed", action="store_true")
    p.add_argument("--caption", default="")
    p.add_argument("--dry-run", action="store_true", help="solo convierte a JPEG; no sube ni publica")
    args = p.parse_args()

    if args.check:
        png = DIR / "output" / "check.png"
        png.parent.mkdir(exist_ok=True)
        Image.new("RGB", (1080, 1920), "#0E1A2B").save(png)
        url = host_publicly(to_jpeg(png, "check"), allow_existing=True)
        create_container(get_token(), url, story=True)
        print("OK: Instagram descargó y validó", url, "(no se publicó nada)")
        return
    if not args.image or not (args.story or args.feed):
        p.error("indica la imagen y --story o --feed (o usa --check)")
    if args.dry_run:
        print("JPEG listo:", to_jpeg(args.image))
        return
    print("Publicado, id:", publish_image(args.image, args.story, args.caption))


if __name__ == "__main__":
    main()
