import os
import re
import time
import fitz
import hashlib
import requests

from datetime import datetime
from bs4 import BeautifulSoup
from urllib.parse import (
    urljoin,
    urlparse,
    urldefrag
)
from collections import deque

from langdetect import detect, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException

DetectorFactory.seed = 0

CARPETA_BASE = "salida"

PROFUNDIDAD_MAX = 3

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/123.0 Safari/537.36"
    ),
    "Accept-Language": "es-ES,es;q=0.9"
}

SOCIALES = [
    "facebook.com",
    "twitter.com",
    "x.com",
    "instagram.com",
    "youtube.com",
    "youtu.be",
    "linkedin.com",
    "tiktok.com",
    "wa.me",
    "whatsapp.com"
]

EXTENSIONES_IMAGEN = (
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".gif",
    ".bmp",
    ".svg"
)


session = requests.Session()
session.headers.update(HEADERS)

SITIOS = [
    {
        "tipo": "crawler",
        "nombre": "diprece",
        "url": "https://diprece.minsal.cl/temas-de-salud/orden-alfabetico/"
    },

    {
        "tipo": "crawler",
        "nombre": "minsal",
        "url": "https://www.minsal.cl/"
    },

    {
        "tipo": "bvs",
        "nombre": "bvs_aps",
        "paginas": 24
    }
]

visitados = set()
pdfs_descargados = set()
imagenes_descargadas = set()
hashes_texto = set()

def normalizar_url(url):

    return url.split("#")[0].strip()


def es_red_social(url):
    url = url.lower()
    return any(red in url for red in SOCIALES)


def limpiar_nombre_archivo(texto):
    texto = re.sub(r'[\\/*?:"<>|=&]', "_", texto)
    return texto[:180]


def es_tld_valido(url):
    try:
        netloc = urlparse(url).netloc.lower()
        partes = netloc.split(".")
        if len(partes) < 2:
            return False
        tld = partes[-1]
        return tld in ["com", "cl", "org"]
    except:
        return False


def hash_texto(texto):
    return hashlib.md5(
        texto.encode("utf-8", errors="ignore")
    ).hexdigest()


def es_texto_espanol(texto):

    try:

        texto_limpio = re.sub(
            r"\s+",
            " ",
            texto
        ).strip()

        if len(texto_limpio) < 80:
            return False

        idioma = detect(texto_limpio)
        return idioma == "es"

    except LangDetectException:
        return False

    except Exception:
        return False

def generar_metadata(
    url="",
    tipo="",
    profundidad="",
    origen="",
    titulo="",
    pdf_url=""
):

    return f"""
URL: {url}
PDF_URL: {pdf_url}
TIPO: {tipo}
TITULO: {titulo}
PROFUNDIDAD: {profundidad}
ORIGEN_LINK: {origen}
FECHA_DESCARGA: {datetime.now()}

==================================================

"""

def extraer_texto_pdf(ruta_pdf):

    texto = ""

    try:
        doc = fitz.open(ruta_pdf)
        for page in doc:
            texto += page.get_text()
        doc.close()

    except Exception as e:
        print("Error leyendo PDF:", e)

    return texto

def extraer_links_pdf(ruta_pdf):
    urls = set()
    try:

        doc = fitz.open(ruta_pdf)
        for page in doc:
            links = page.get_links()
            for link in links:
                uri = link.get("uri")
                if uri:
                    urls.add(uri)
        doc.close()

    except Exception as e:
        print("Error links PDF:", e)

    return urls

def guardar_texto(
    ruta,
    metadata,
    texto
):

    if not es_texto_espanol(texto):

        print("Texto ignorado (no español)")
        return

    texto_hash = hash_texto(texto)

    if texto_hash in hashes_texto:
        return

    hashes_texto.add(texto_hash)

    with open(
        ruta,
        "w",
        encoding="utf-8"
    ) as f:

        f.write(metadata)
        f.write(texto)

    print("Texto guardado:", ruta)

def descargar_imagen(
    url,
    carpeta_imagenes
):

    if url in imagenes_descargadas:
        return

    try:

        print("Descargando imagen:", url)

        res = session.get(
            url,
            stream=True,
            timeout=30
        )

        if res.status_code != 200:
            return

        extension = os.path.splitext(
            urlparse(url).path
        )[1]

        if not extension:
            extension = ".jpg"

        nombre = limpiar_nombre_archivo(url)

        ruta = os.path.join(
            carpeta_imagenes,
            nombre + extension
        )

        with open(ruta, "wb") as f:

            for chunk in res.iter_content(8192):

                if chunk:
                    f.write(chunk)

        imagenes_descargadas.add(url)

    except Exception as e:

        print("Error imagen:", e)

def descargar_pdf(
    url,
    carpeta_pdfs,
    carpeta_textos,
    profundidad,
    origen
):

    url = normalizar_url(url)

    if url in pdfs_descargados:
        return []

    nuevos_links = []

    try:

        print("Descargando PDF:", url)

        res = session.get(
            url,
            stream=True,
            timeout=60
        )

        if res.status_code != 200:
            return []

        nombre = limpiar_nombre_archivo(url)

        ruta_pdf = os.path.join(
            carpeta_pdfs,
            nombre + ".pdf"
        )

        with open(ruta_pdf, "wb") as f:

            for chunk in res.iter_content(8192):

                if chunk:
                    f.write(chunk)

        # VALIDAR PDF
        try:
            fitz.open(ruta_pdf)
        except:
            os.remove(ruta_pdf)
            return []

        pdfs_descargados.add(url)

        texto = extraer_texto_pdf(ruta_pdf)

        if texto.strip():

            metadata = generar_metadata(
                url=url,
                tipo="PDF",
                profundidad=profundidad,
                origen=origen,
                titulo=os.path.basename(ruta_pdf),
                pdf_url=url
            )

            ruta_txt = os.path.join(
                carpeta_textos,
                nombre + ".txt"
            )

            guardar_texto(
                ruta_txt,
                metadata,
                texto
            )

        links_pdf = extraer_links_pdf(ruta_pdf)

        for link in links_pdf:

            link = normalizar_url(link)

            if es_red_social(link):
                continue

            if not es_tld_valido(link):
                continue

            nuevos_links.append(link)

    except Exception as e:

        print("Error PDF:", e)

    return nuevos_links


def extraer_contenido(soup):

    contenido = soup.find("main")

    if not contenido:
        contenido = soup.body

    if not contenido:
        return ""

    textos = []

    elementos = [
        "h1",
        "h2",
        "h3",
        "h4",
        "p",
        "li"
    ]

    for tag in contenido.find_all(elementos):
        texto = tag.get_text(
            separator=" ",
            strip=True
        )
        if not texto:
            continue
        if len(texto) < 10:
            continue

        if tag.name == "h1":
            textos.append(
                f"\n\n=== {texto.upper()} ===\n"
            )

        elif tag.name == "h2":
            textos.append(
                f"\n\n-- {texto} --\n"
            )

        elif tag.name == "h3":
            textos.append(
                f"\n\n> {texto}\n"
            )

        else:
            textos.append(texto)

    return "\n".join(textos)

def obtener_soup(url):
    try:
        res = session.get(
            url,
            timeout=30
        )
        res.raise_for_status()
        return BeautifulSoup(
            res.text,
            "html.parser"
        )

    except Exception as e:
        print("Error página:", e)
        return None

def es_link_valido(url):

    bloqueadas = [
        "category",
        "tag",
        "author",
        "wp-admin",
        "feed",
        "?s=",
        "privacidad"
    ]

    return not any(
        p in url.lower()
        for p in bloqueadas
    )

def obtener_links(
    soup,
    base_url,
    carpeta_pdfs,
    carpeta_textos,
    carpeta_imagenes,
    profundidad
):

    links = set()

    main = soup.find("main")

    if not main:
        main = soup.body

    if not main:
        return []

    for a in main.find_all("a", href=True):

        href = urljoin(
            base_url,
            a["href"]
        )

        href = normalizar_url(href)

        href, _ = urldefrag(href)

        href_lower = href.lower()

        if es_red_social(href):
            continue

        if not es_tld_valido(href):
            continue

        if href_lower.endswith(".mp4"):
            continue

        if href_lower.endswith(
            EXTENSIONES_IMAGEN
        ):

            descargar_imagen(
                href,
                carpeta_imagenes
            )
            continue

        if ".pdf" in href_lower:
            nuevos = descargar_pdf(
                href,
                carpeta_pdfs,
                carpeta_textos,
                profundidad + 1,
                base_url
            )

            links.update(nuevos)
            continue
        if es_link_valido(href):
            links.add(href)
    return list(links)

def guardar_visitados(
    visitados,
    carpeta_logs
):
    ruta = os.path.join(
        carpeta_logs,
        "visitados.txt"
    )

    with open(
        ruta,
        "w",
        encoding="utf-8"
    ) as f:
        for url in sorted(visitados):
            f.write(url + "\n")

def crawl(
    base_url,
    carpeta_textos,
    carpeta_pdfs,
    carpeta_logs,
    carpeta_imagenes
):

    cola = deque()

    cola.append(
        (
            base_url,
            0,
            "PAGINA_INICIAL"
        )
    )

    while cola:

        (
            url,
            profundidad,
            origen
        ) = cola.popleft()

        url = normalizar_url(url)
        if url in visitados:
            continue

        if profundidad > PROFUNDIDAD_MAX:
            continue

        visitados.add(url)

        print(
            f"\n[{len(visitados)}]"
            f" PROFUNDIDAD {profundidad}"
            f" -> {url}"
        )

        time.sleep(0.5)

        try:
            if ".pdf" in url.lower():
                nuevos = descargar_pdf(
                    url,
                    carpeta_pdfs,
                    carpeta_textos,
                    profundidad,
                    origen
                )

                for link in nuevos:
                    cola.append(
                        (
                            link,
                            profundidad + 1,
                            url
                        )
                    )

                continue

            soup = obtener_soup(url)

            if not soup:
                continue
            titulo = ""

            if soup.title:
                titulo = soup.title.get_text(
                    strip=True
                )
            texto = extraer_contenido(soup)
            if texto and len(texto) > 200:
                metadata = generar_metadata(
                    url=url,
                    tipo="HTML",
                    profundidad=profundidad,
                    origen=origen,
                    titulo=titulo
                )
                nombre = limpiar_nombre_archivo(url)
                ruta_txt = os.path.join(
                    carpeta_textos,
                    nombre + ".txt"
                )

                guardar_texto(
                    ruta_txt,
                    metadata,
                    texto
                )
            links = obtener_links(
                soup,
                url,
                carpeta_pdfs,
                carpeta_textos,
                carpeta_imagenes,
                profundidad
            )

            print(
                f"Links encontrados: {len(links)}"
            )
            for link in links:
                if link not in visitados:
                    cola.append(
                        (
                            link,
                            profundidad + 1,
                            url
                        )
                    )

        except Exception as e:
            print("Error crawler:", e)

    guardar_visitados(
        visitados,
        carpeta_logs
    )

def construir_url_bvs(page):
    return (
        "https://pesquisa.bvsalud.org/portal/"
        "?output=site"
        "&lang=es"
        f"&from={((page-1)*20)+1}"
        "&sort="
        "&format=summary"
        "&count=20"
        "&fb="
        f"&page={page}"
        "&tab="
        "&filter%5Bdb%5D%5B%5D=MINSALCHILE"
        "&filter%5Bmj_cluster%5D%5B%5D=Atenci%C3%B3n+Primaria+de+Salud"
        "&range_year_start="
        "&range_year_end="
        "&skfp="
        "&index="
        "&q="
    )


def crawl_bvs(
    paginas,
    carpeta_pdfs,
    carpeta_textos,
    carpeta_logs
):

    todos_articulos = set()

    for pagina in range(1, paginas + 1):
        print("\n" + "=" * 60)
        print(f"BVS PAGINA {pagina}/{paginas}")
        url = construir_url_bvs(pagina)
        try:
            html = session.get(
                url,
                timeout=60
            ).text

            soup = BeautifulSoup(
                html,
                "html.parser"
            )

            for a in soup.find_all(
                "a",
                href=True
            ):
                href = a["href"]
                if "/portal/resource/" in href:
                    full = urljoin(
                        "https://pesquisa.bvsalud.org",
                        href
                    )
                    todos_articulos.add(
                        full
                    )

        except Exception as e:

            print("Error BVS:", e)

        time.sleep(1)

    for i, articulo in enumerate(
        sorted(todos_articulos),
        start=1
    ):

        print("\n" + "-" * 60)
        print(f"[{i}/{len(todos_articulos)}]")
        print(articulo)

        try:

            html = session.get(
                articulo,
                timeout=60
            ).text

            soup = BeautifulSoup(
                html,
                "html.parser"
            )

            pdf_url = None

            for a in soup.find_all(
                "a",
                href=True
            ):

                texto = a.get_text(
                    " ",
                    strip=True
                ).lower()

                href = a["href"]

                if (
                    "texto completo" in texto
                    or href.lower().endswith(".pdf")
                ):

                    pdf_url = urljoin(
                        articulo,
                        href
                    )

                    break

            if not pdf_url:
                print("No PDF")
                continue

            print("PDF:", pdf_url)
            descargar_pdf(
                pdf_url,
                carpeta_pdfs,
                carpeta_textos,
                0,
                articulo
            )
        except Exception as e:
            print("Error artículo:", e)

        time.sleep(1)

    guardar_visitados(
        todos_articulos,
        carpeta_logs
    )

if __name__ == "__main__":

    for sitio in SITIOS:

        nombre = sitio["nombre"]

        print("\n" + "=" * 80)
        print("INICIANDO:", nombre)
        print("=" * 80)

        carpeta_sitio = os.path.join(
            CARPETA_BASE,
            nombre
        )

        carpeta_pdfs = os.path.join(
            carpeta_sitio,
            "pdfs"
        )

        carpeta_textos = os.path.join(
            carpeta_sitio,
            "textos"
        )

        carpeta_logs = os.path.join(
            carpeta_sitio,
            "logs"
        )

        carpeta_imagenes = os.path.join(
            carpeta_sitio,
            "imagenes"
        )

        os.makedirs(carpeta_sitio, exist_ok=True)
        os.makedirs(carpeta_pdfs, exist_ok=True)
        os.makedirs(carpeta_textos, exist_ok=True)
        os.makedirs(carpeta_logs, exist_ok=True)
        os.makedirs(carpeta_imagenes, exist_ok=True)

        if sitio["tipo"] == "crawler":

            crawl(
                sitio["url"],
                carpeta_textos,
                carpeta_pdfs,
                carpeta_logs,
                carpeta_imagenes
            )

        elif sitio["tipo"] == "bvs":

            crawl_bvs(
                sitio["paginas"],
                carpeta_pdfs,
                carpeta_textos,
                carpeta_logs
            )

    print("\n✔ TERMINADO")
    print("URLs visitadas:", len(visitados))
    print("PDFs:", len(pdfs_descargados))
    print("Imágenes:", len(imagenes_descargadas))