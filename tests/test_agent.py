
from src.agent.agent_graph import run_foodops_agent


if __name__ == "__main__":

    print("\n========== TEST 1 : RAG ==========")

    result = run_foodops_agent(
        "Quels ingrédients faut-il pour préparer une salade de poulet ?"
    )
    print(result)

    print("\n========== TEST 2 : STOCK ==========")

    result = run_foodops_agent(
        "Quels produits sont en stock faible ?"
    )
    print(result)

    print("\n========== TEST 3 : VISION ==========")

    result = run_foodops_agent(
        "Analyse cette photo d'ingrédients",
        image_path="data/images/test_ingredients.jpg"
    )
    print(result)
