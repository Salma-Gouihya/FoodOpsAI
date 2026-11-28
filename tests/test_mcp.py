
import json

from src.mcp.server import (
    get_inventory,
    prepare_restock_request
)


if __name__ == "__main__":

    print("\n===== TEST 1 : CONSULTATION DU STOCK =====")

    inventory = json.loads(get_inventory())

    print(f"Nombre de produits : {len(inventory)}")

    for product in inventory:
        print(
            f"- {product['product_name']} : "
            f"{product['quantity']} {product['unit']}"
        )

    print("\n===== TEST 2 : BROUILLON DE RÉAPPROVISIONNEMENT =====")

    result = prepare_restock_request(
        product_id="P001",
        quantity=5
    )

    print(result)
