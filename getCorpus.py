import os
import re
from glob import glob
import emoji

CARPETAS = [
    "salida/bvs_aps/textos",
    "salida/minsal/textos",
    "salida/diprece/textos",
    "texto_imagenes"
]

SALIDA = "salida_limpia.txt"

def archivo_es_texto(ruta, bytes_prueba=2048):
    try:
        with open(ruta, "rb") as f:
            bloque = f.read(bytes_prueba)
        if b"\x00" in bloque:
            return False
        bloque.decode("utf-8")
        return True
    except:
        return False


def es_linea_simbolos(texto):
    texto = texto.strip()
    if not texto:
        return True

    return re.fullmatch(
        r"[\W_]+",
        texto
    ) is not None

def eliminar_emojis(texto):
    return emoji.replace_emoji(
        texto,
        replace=""
    )

def tiene_menos_de_4_palabras(texto):
    palabras = re.findall(
        r"\b\w+\b",
        texto
    )
    return len(palabras) < 4

def es_linea_metadata(linea):
    texto = linea.strip().lower()
    patrones = [
        r"^url:",
        r"^pdf_url:",
        r"^titulo:",
        r"^origen_link:",
        r"^fecha_descarga:",
    ]

    return any(
        re.search(p, texto)
        for p in patrones
    )

def es_cita_parentesis(linea):

    linea = linea.strip()

    return re.fullmatch(
        r"\([^()\n]+\)\[\d+\]",
        linea
    ) is not None

def parece_ingles(texto):
    texto_lower = texto.lower()
    palabras_ingles = {
        "the", "and", "is", "are", "this", "that",
        "with", "from", "for", "you", "your",
        "have", "has", "was", "were", "will",
        "can", "not", "all", "any", "new",
        "use", "used", "using", "english"
    }

    palabras = set(
        re.findall(
            r"\b[a-z]+\b",
            texto_lower
        )
    )

    coincidencias = len(
        palabras & palabras_ingles
    )

    return coincidencias >= 2


def es_linea_separadora(linea):
    linea = linea.strip()
    return re.fullmatch(
        r"[=\-_]{5,}",
        linea
    ) is not None


def es_indice(linea):
    linea = linea.strip()
    return re.search(
        r"\.{4,}",
        linea
    ) is not None


def es_linea_numerica(linea):
    tokens = linea.split()
    if len(tokens) < 4:
        return False
    numeros = 0
    for t in tokens:
        t = t.replace(",", ".")
        if re.fullmatch(
            r"[-+]?\d+(\.\d+)?",
            t
        ):
            numeros += 1

    return numeros / len(tokens) > 0.7


def es_cita_numerica(linea):
    return re.search(
        r"\s\d+\.\d+(,\s*\d+\.\d+)*$",
        linea
    ) is not None


def tiene_demasiados_numeros(linea):
    numeros = re.findall(
        r"\d+[.,]?\d*",
        linea
    )

    return len(numeros) > 8


def tiene_pocas_letras_y_muchos_numeros(linea):
    letras = re.findall(
        r"[a-zA-ZáéíóúÁÉÍÓÚñÑ]",
        linea
    )

    numeros = re.findall(
        r"\d+[.,]?\d*",
        linea
    )

    return (
        len(letras) < 5
        and len(numeros) > 2
    )

def eliminar_corchetes_numericos(texto):
    return re.sub(
        r"\[\d+\]",
        "",
        texto
    )

def es_cita_bibliografica(linea):
    linea = linea.strip()
    texto = linea.lower()

    patrones = [

        # autores/referencias
        r"\bet al\b",
        r"\bdoi\b",
        r"\bpmid\b",
        r"\bpubmed\b",
        r"\bcited\b",
        r"\binternet\b",
        r"\bavailable from\b",

        # revistas científicas
        r"journal",
        r"medicine",
        r"medical",
        r"health",
        r"health care",
        r"social science",

        # formatos científicos
        r"\(\d{4}\)",
        r"\d+\(\d+\)",
        r"\d+[-–]\d+",

        # urls
        r"http[s]?://",
        r"www\.",

        # instituciones
        r"ministerio de salud",
        r"evipnet",

        # keywords frecuentes
        r"primary health care",
        r"waiting time",
        r"satisfaction",
        r"perception",
        r"rapid response review",
    ]

    coincidencias = sum(
        bool(re.search(p, texto))
        for p in patrones
    )

    return coincidencias >= 2

def limpiar_texto(texto):

    lineas_limpias = []
    linea_anterior = None

    for linea in texto.splitlines():

        linea = linea.strip()

        if linea.startswith("Origen del texto:"):
            lineas_limpias.append(linea)
            continue

        linea = linea.strip()
        linea = eliminar_corchetes_numericos(linea)

        # vacías
        if not linea:
            continue
        
        #Emojis
        linea = eliminar_emojis(linea)

        # citas tipo (Autor, Año)[8]
        if es_cita_parentesis(linea):
            continue

        # separadores
        if es_linea_separadora(linea):
            continue

        # símbolos
        if es_linea_simbolos(linea):
            continue

        #Metadata
        if es_linea_metadata(linea):
            continue

        # índices
        if es_indice(linea):
            continue

        # citas numéricas
        if es_cita_numerica(linea):
            continue

        # citas bibliográficas
        if es_cita_bibliografica(linea):
            continue

        # tablas numéricas
        if es_linea_numerica(linea):
            continue

        # demasiados números
        if tiene_demasiados_numeros(linea):
            continue

        # pocas letras + muchos números
        if tiene_pocas_letras_y_muchos_numeros(linea):
            continue

        # menos de 4 palabras
        if tiene_menos_de_4_palabras(linea):
            continue

        # inglés
        if parece_ingles(linea):
            continue

        if linea == linea_anterior:
            continue

        linea_anterior = linea

        lineas_limpias.append(linea)

    return "\n".join(lineas_limpias)


with open(
    SALIDA,
    "w",
    encoding="utf-8"
) as salida:
    for carpeta in CARPETAS:
        print(
            f"\nExplorando carpeta: {carpeta}"
        )
        archivos = glob(
            os.path.join(
                carpeta,
                "*.txt"
            )
        )
        for archivo in archivos:
            print(
                f"Procesando: {archivo}"
            )
            if not archivo_es_texto(archivo):

                print(
                    f"[IGNORADO BINARIO] {archivo}"
                )
                continue

            try:
                with open(
                    archivo,
                    "r",
                    encoding="utf-8",
                    errors="replace"
                ) as f:
                    contenido = f.read()
                contenido_limpio = limpiar_texto(
                    contenido
                )

                # evitar vacíos
                if not contenido_limpio.strip():
                    continue
                salida.write(contenido_limpio)
            except Exception as e:
                print(
                    f"[ERROR] {archivo}: {e}"
                )

print("\nFINALIZADO")
print(
    f"Archivo generado: {SALIDA}"
)