
from pathlib import Path
import mimetypes

from google.genai import types
from src.generation.gemini_client import client, MODEL_NAME


def analyze_ingredient_image(image_path: str) -> str:
    """
    Analyse une image et décrit les ingrédients visibles.
    Ne détermine pas la fraîcheur ni la sécurité alimentaire.
    """

    path = Path(image_path)

    if not path.exists():
        raise FileNotFoundError(f"Image introuvable : {path}")

    mime_type, _ = mimetypes.guess_type(path)

    if mime_type not in ("image/jpeg", "image/png", "image/webp"):
        raise ValueError("Formats acceptés : JPG, JPEG, PNG et WEBP.")

    image_part = types.Part.from_bytes(
        data=path.read_bytes(),
        mime_type=mime_type
    )

    prompt = """
    Tu es FoodOps AI, un assistant spécialisé dans les opérations
    de restauration.

    Analyse cette photographie et réponds en français.

    1. Identifie les ingrédients que tu peux reconnaître.
    2. Décris brièvement leurs caractéristiques visibles.
    3. Signale les éléments incertains.
    4. Propose quelques idées de recettes adaptées aux ingrédients
       identifiés, sans inventer d'ingrédients présents sur la photo.

    Règles :
    - Ne prétends pas identifier avec certitude un élément ambigu.
    - Ne conclus pas sur la fraîcheur ou la sécurité alimentaire.
    - Distingue clairement les observations des suggestions.
    - Si l'image est floue ou inexploitable, indique-le.
    """

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=[prompt, image_part]
    )

    return response.text or "Aucune analyse n'a été générée."
