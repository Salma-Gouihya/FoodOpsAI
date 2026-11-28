
import json
import uuid

from datetime import datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from src.inventory.inventory_manager import load_inventory


BASE_DIR = Path(__file__).resolve().parents[2]

REQUESTS_DIR = BASE_DIR / "data" / "restock_requests"

mcp = FastMCP("FoodOps AI")


@mcp.tool()
def get_inventory() -> str:
    """
    Consulte les produits et les quantités disponibles
    dans le fichier d'inventaire.
    """

    df = load_inventory()

    products = df.to_dict(orient="records")

    # Convertir les dates en chaînes JSON
    for product in products:
        expiry = product.get("expiry_date")

        if expiry is not None:
            product["expiry_date"] = str(expiry)

    return json.dumps(
        products,
        ensure_ascii=False,
        indent=2
    )


@mcp.tool()
def prepare_restock_request(
    product_id: str,
    quantity: float
) -> str:
    """
    Prépare un brouillon de demande de réapprovisionnement.

    Cette fonction ne modifie pas le stock
    et ne passe aucune commande réelle.
    Une validation humaine est obligatoire.
    """

    if quantity <= 0:
        return "Erreur : la quantité doit être positive."

    df = load_inventory()

    product = df[df["product_id"] == product_id]

    if product.empty:
        return f"Erreur : produit {product_id} introuvable."

    row = product.iloc[0]

    REQUESTS_DIR.mkdir(parents=True, exist_ok=True)

    request_id = str(uuid.uuid4())[:8]

    draft = {
        "request_id": request_id,
        "product_id": product_id,
        "product_name": str(row["product_name"]),
        "current_quantity": float(row["quantity"]),
        "requested_quantity": float(quantity),
        "unit": str(row["unit"]),
        "status": "PENDING_APPROVAL",
        "created_at": datetime.now().isoformat(),
        "human_approval_required": True
    }

    file_path = REQUESTS_DIR / f"request_{request_id}.json"

    file_path.write_text(
        json.dumps(draft, ensure_ascii=False, indent=4),
        encoding="utf-8"
    )

    return (
        "BROUILLON DE RÉAPPROVISIONNEMENT CRÉÉ\n\n"
        + json.dumps(draft, ensure_ascii=False, indent=4)
        + "\n\nStatut : EN ATTENTE DE VALIDATION HUMAINE."
        + "\nAucune commande réelle n'a été passée."
        + "\nLe stock n'a pas été modifié."
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
