import os
import time
from pathlib import Path

from google import genai
from PIL import Image

from dotenv import load_dotenv
import os

load_dotenv()

API_KEY = os.getenv("API_KEY")

INPUT_FOLDER = "imagenes_apuntes"

OUTPUT_FOLDER = "textos_imagenes"

MODEL_NAME = "gemini-2.5-flash"

# Espera entre ciclos (24 horas)
WAIT_TIME_SECONDS = 60 * 60 * 24

# Extensiones válidas
VALID_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp"
}

client = genai.Client(api_key=API_KEY)

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

while True:
    print("INICIANDO NUEVO CICLO")
    if not os.path.exists(INPUT_FOLDER):
        print(f"La carpeta '{INPUT_FOLDER}' no existe.")
        print("Esperando 24 horas...\n")

        time.sleep(WAIT_TIME_SECONDS)
        continue

    image_files = []

    for path in Path(INPUT_FOLDER).rglob("*"):

        if path.is_file() and path.suffix.lower() in VALID_EXTENSIONS:
            image_files.append(path)

    image_files.sort()

    print(f"Se encontraron {len(image_files)} imágenes.\n")

    for index, image_path in enumerate(image_files, start=1):

        print(f"[{index}/{len(image_files)}] Procesando: {image_path.name}")

        try:

            img = Image.open(image_path)

            prompt = """
                Transcribe literalmente TODO el texto visible en la imagen.

                REGLAS:
                - No resumas.
                - No interpretes.
                - No corrijas errores.
                - No agregues palabras.
                - Mantén saltos de línea.
                - Devuelve únicamente el texto contenido en la imagen.
                """

            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=[prompt, img]
            )

            extracted_text = response.text.strip()

            if not extracted_text:
                extracted_text = "[NO SE DETECTÓ TEXTO]"

            txt_name = image_path.stem + ".txt"
            txt_path = Path(OUTPUT_FOLDER) / txt_name

            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(extracted_text)

            print(f"Texto guardado en: {txt_name}")

            os.remove(image_path)

            print("Imagen eliminada.\n")

            time.sleep(1)

        except Exception as e:

            print(f"ERROR con {image_path.name}")
            print(e)
            print()

    print("Ciclo terminado.")
    print("Esperando 24 horas para el próximo análisis...\n")

    time.sleep(WAIT_TIME_SECONDS)