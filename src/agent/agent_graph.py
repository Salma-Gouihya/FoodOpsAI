
from typing import TypedDict, Optional
from pathlib import Path

from langgraph.graph import StateGraph, START, END

from src.rag.rag_chain import answer_question
from src.inventory.inventory_manager import (
    get_low_stock,
    get_expiring_products,
    get_inventory_summary
)
from src.vision.image_analyzer import analyze_ingredient_image


# 1. Etat partagé entre les noeuds
class FoodOpsState(TypedDict):
    request: str
    image_path: Optional[str]
    route: str
    response: str


# 2. Identifier le type de demande
def classify_request(state: FoodOpsState):
    request = state["request"].lower()

    image_keywords = [
        "photo", "image", "photographie",
        "ingrédients visibles", "identifier les légumes"
    ]

    inventory_keywords = [
        "stock", "inventaire", "quantité",
        "rupture", "réapprovisionnement",
        "produits manquants", "expiration",
        "expire", "seuil"
    ]

    if state.get("image_path"):
        route = "vision"

    elif any(word in request for word in image_keywords):
        route = "vision"

    elif any(word in request for word in inventory_keywords):
        route = "inventory"

    else:
        route = "rag"

    print(f"\n[Agent] Module sélectionné : {route}")

    return {"route": route}


# 3. Noeud RAG
def rag_node(state: FoodOpsState):
    result = answer_question(state["request"])
    return {"response": result}


# 4. Noeud Stock
def inventory_node(state: FoodOpsState):
    summary = get_inventory_summary()
    low_stock = get_low_stock()
    expiring = get_expiring_products(days=3)

    lines = [
        "=== RAPPORT DU STOCK FOODOPS AI ===",
        f"Nombre total de produits : {summary['total_products']}",
        f"Nombre de catégories : {summary['total_categories']}",
        f"Produits en stock faible : {summary['low_stock_count']}",
        "",
        "PRODUITS SOUS LE SEUIL MINIMUM :"
    ]

    if low_stock.empty:
        lines.append("Aucun produit sous le seuil minimum.")
    else:
        for _, row in low_stock.iterrows():
            lines.append(
                f"- {row['product_name']} : "
                f"{row['quantity']} {row['unit']} "
                f"(minimum : {row['min_quantity']} {row['unit']})"
            )

    lines.extend(["", "PRODUITS AVEC DATE PROCHE (3 JOURS) :"])

    if expiring.empty:
        lines.append("Aucun produit dans cette période.")
    else:
        for _, row in expiring.iterrows():
            expiry = row["expiry_date"].strftime("%d/%m/%Y")
            lines.append(
                f"- {row['product_name']} : date enregistrée {expiry}"
            )

    lines.extend([
        "",
        "Ces informations proviennent du fichier d'inventaire.",
        "Les dates sont des données enregistrées, "
        "pas une évaluation de la sécurité alimentaire."
    ])

    return {"response": "\n".join(lines)}


# 5. Noeud Vision
def vision_node(state: FoodOpsState):
    image_path = state.get("image_path")

    if not image_path:
        return {
            "response": (
                "Veuillez fournir le chemin d'une image "
                "pour effectuer l'analyse visuelle."
            )
        }

    result = analyze_ingredient_image(image_path)
    return {"response": result}


# 6. Construire le graphe
workflow = StateGraph(FoodOpsState)

workflow.add_node("classify", classify_request)
workflow.add_node("rag", rag_node)
workflow.add_node("inventory", inventory_node)
workflow.add_node("vision", vision_node)

workflow.add_edge(START, "classify")

workflow.add_conditional_edges(
    "classify",
    lambda state: state["route"],
    {
        "rag": "rag",
        "inventory": "inventory",
        "vision": "vision"
    }
)

workflow.add_edge("rag", END)
workflow.add_edge("inventory", END)
workflow.add_edge("vision", END)

foodops_agent = workflow.compile()


# 7. Fonction principale
def run_foodops_agent(
    request: str,
    image_path: Optional[str] = None
) -> str:

    if not request.strip():
        return "Veuillez saisir une demande."

    if image_path and not Path(image_path).is_file():
        return "Le fichier image indiqué est introuvable."

    initial_state = {
        "request": request,
        "image_path": image_path,
        "route": "",
        "response": ""
    }

    result = foodops_agent.invoke(initial_state)

    return result["response"]
