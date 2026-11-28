
from pathlib import Path
import json

import pandas as pd
import plotly.express as px
import streamlit as st

from src.agent.agent_graph import run_foodops_agent
from src.inventory.inventory_manager import (
    load_inventory,
    get_low_stock,
    get_expiring_products,
    get_expired_products,
    get_inventory_summary
)
from src.mcp.server import prepare_restock_request


# ==========================================
# CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = BASE_DIR / "data" / "images"
REQUESTS_DIR = BASE_DIR / "data" / "restock_requests"

IMAGES_DIR.mkdir(parents=True, exist_ok=True)
REQUESTS_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(
    page_title="FoodOps AI",
    page_icon="🍽️",
    layout="wide"
)


# ==========================================
# STYLE ET EN-TETE
# ==========================================

st.title("🍽️ FoodOps AI")

st.markdown(
    """
    ### Assistant intelligent pour les opérations de restauration

    Analyse documentaire • Intelligence artificielle visuelle
    • Gestion intelligente du stock
    """
)

st.divider()


# ==========================================
# FONCTIONS UTILITAIRES
# ==========================================

def save_uploaded_image(uploaded_file):
    suffix = Path(uploaded_file.name).suffix.lower()

    if suffix not in [".jpg", ".jpeg", ".png", ".webp"]:
        raise ValueError("Format d'image non accepté.")

    image_path = IMAGES_DIR / f"uploaded_image{suffix}"

    image_path.write_bytes(uploaded_file.getvalue())

    return image_path


def get_restock_requests():
    requests = []

    for file_path in REQUESTS_DIR.glob("request_*.json"):
        try:
            data = json.loads(
                file_path.read_text(encoding="utf-8")
            )
            requests.append(data)
        except (OSError, json.JSONDecodeError):
            continue

    return sorted(
        requests,
        key=lambda item: item.get("created_at", ""),
        reverse=True
    )


def update_restock_request_status(request_id, new_status):
    """Met à jour le statut d'une demande sans modifier le stock."""
    allowed_statuses = {"APPROVED", "REJECTED"}
    if new_status not in allowed_statuses:
        raise ValueError("Statut de demande non autorisé.")

    for file_path in REQUESTS_DIR.glob("request_*.json"):
        try:
            data = json.loads(file_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue

        if data.get("request_id") == request_id:
            current_status = data.get("status")
            if current_status != "PENDING_APPROVAL":
                raise ValueError("Cette demande a déjà été traitée.")

            data["status"] = new_status
            data["reviewed_at"] = pd.Timestamp.now().isoformat()
            file_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=4),
                encoding="utf-8"
            )
            return data

    raise FileNotFoundError("Demande introuvable.")


# ==========================================
# NAVIGATION
# ==========================================

tab_assistant, tab_stock, tab_restock = st.tabs(
    [
        "🤖 Assistant intelligent",
        "📦 Gestion du stock",
        "🛒 Réapprovisionnement"
    ]
)


# ==========================================
# PAGE 1 : ASSISTANT
# ==========================================

with tab_assistant:

    st.header("Assistant FoodOps AI")

    st.write(
        "Posez une question sur vos recettes, vos procédures "
        "ou votre inventaire."
    )

    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Affichage de l'historique
    for message in st.session_state.messages:

        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Upload d'une image
    st.subheader("Analyse visuelle des ingrédients")

    uploaded_image = st.file_uploader(
        "Importer une photographie",
        type=["jpg", "jpeg", "png", "webp"],
        key="ingredient_image"
    )

    if uploaded_image:

        st.image(
            uploaded_image,
            caption="Photographie sélectionnée",
            width=350
        )

        if st.button(
            "🔍 Analyser cette image",
            key="analyze_image"
        ):

            try:
                image_path = save_uploaded_image(uploaded_image)

                prompt = "Analyse cette photo d'ingrédients."

                with st.spinner("Analyse de l'image en cours..."):

                    result = run_foodops_agent(
                        prompt,
                        image_path=str(image_path)
                    )

                st.session_state.messages.append({
                    "role": "user",
                    "content": "Analyse cette photo d'ingrédients."
                })

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": result
                })

                st.rerun()

            except Exception as error:
                st.error(f"Erreur pendant l'analyse : {error}")

    st.divider()

    # Chat textuel
    question = st.chat_input(
        "Posez votre question à FoodOps AI..."
    )

    if question:

        st.session_state.messages.append({
            "role": "user",
            "content": question
        })

        with st.spinner("FoodOps AI prépare sa réponse..."):

            try:
                response = run_foodops_agent(question)

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": response
                })

            except Exception as error:
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": f"Une erreur est survenue : {error}"
                })

        st.rerun()


# ==========================================
# PAGE 2 : GESTION DU STOCK
# ==========================================

with tab_stock:

    st.header("Tableau de bord du stock")

    try:

        summary = get_inventory_summary()
        low_stock = get_low_stock()
        expiring = get_expiring_products(days=3)
        expired = get_expired_products()
        inventory = load_inventory()

        # Indicateurs principaux
        col1, col2, col3, col4 = st.columns(4)

        col1.metric("📦 Produits enregistrés", summary["total_products"])
        col2.metric(
            "⚠️ Stock faible",
            summary["low_stock_count"],
            delta="À réapprovisionner" if summary["low_stock_count"] else "Tout va bien",
            delta_color="inverse" if summary["low_stock_count"] else "normal"
        )
        col3.metric(
            "📅 Dates proches",
            len(expiring),
            delta="À surveiller" if len(expiring) else "Aucune alerte",
            delta_color="inverse" if len(expiring) else "normal"
        )
        col4.metric("🏷️ Catégories", summary["total_categories"])

        st.divider()

        st.subheader("📊 Répartition des produits par catégorie")
        category_counts = (
            inventory.groupby("category", as_index=False)
            .agg(nombre_produits=("product_id", "count"))
            .sort_values("nombre_produits", ascending=False)
        )

        if not category_counts.empty:
            fig = px.bar(
                category_counts,
                x="category",
                y="nombre_produits",
                color="category",
                text="nombre_produits",
                labels={
                    "category": "Catégorie",
                    "nombre_produits": "Nombre de produits"
                },
                title="Nombre de références par catégorie"
            )
            fig.update_layout(
                showlegend=False,
                xaxis_title="Catégorie",
                yaxis_title="Nombre de produits"
            )
            st.plotly_chart(fig, width="stretch")

        st.subheader("🛒 Suivi des demandes de réapprovisionnement")
        saved_requests = get_restock_requests()
        pending_count = sum(
            item.get("status") == "PENDING_APPROVAL" for item in saved_requests
        )
        approved_count = sum(
            item.get("status") == "APPROVED" for item in saved_requests
        )
        rejected_count = sum(
            item.get("status") == "REJECTED" for item in saved_requests
        )

        req1, req2, req3 = st.columns(3)
        req1.metric("🟠 En attente", pending_count)
        req2.metric("🟢 Approuvées", approved_count)
        req3.metric("🔴 Refusées", rejected_count)

        st.subheader("Inventaire complet")

        st.dataframe(
            inventory,
            width="stretch",
            hide_index=True
        )

        st.subheader("⚠️ Alertes de stock faible")

        if low_stock.empty:
            st.success("Aucun produit sous le seuil minimum.")
        else:
            st.error(
                f"{len(low_stock)} produit(s) sont sous leur seuil minimum."
            )
            low_stock_display = low_stock[
                [
                    "product_id",
                    "product_name",
                    "quantity",
                    "unit",
                    "min_quantity"
                ]
            ].copy()
            low_stock_display["alerte"] = "Stock faible"

            st.dataframe(
                low_stock_display,
                width="stretch",
                hide_index=True
            )

        st.subheader("🚨 Produits expirés")

        if expired.empty:
            st.success("Aucun produit avec une date d'expiration dépassée.")
        else:
            st.error(
                f"{len(expired)} produit(s) ont une date d'expiration dépassée."
            )

            st.dataframe(
                expired[
                    [
                        "product_id",
                        "product_name",
                        "quantity",
                        "unit",
                        "expiry_date"
                    ]
                ],
                width="stretch",
                hide_index=True
            )

        st.subheader("📅 Dates proches (3 jours)")

        if expiring.empty:
            st.success("Aucune date proche enregistrée dans les 3 prochains jours.")
        else:
            st.warning(
                f"{len(expiring)} produit(s) ont une date enregistrée "
                "dans les 3 prochains jours."
            )
            st.dataframe(
                expiring[
                    [
                        "product_name",
                        "quantity",
                        "unit",
                        "expiry_date"
                    ]
                ],
                width="stretch",
                hide_index=True
            )

        st.caption(
            "Les alertes sont calculées à partir des données "
            "du fichier CSV de démonstration."
        )

    except Exception as error:
        st.error(f"Erreur lors du chargement du stock : {error}")


# ==========================================
# PAGE 3 : REAPPROVISIONNEMENT
# ==========================================

with tab_restock:

    st.header("Demandes de réapprovisionnement")

    st.write(
        "Préparez une demande à partir de l'inventaire. "
        "Chaque demande nécessite une validation humaine."
    )

    try:

        inventory = load_inventory()

        with st.form("restock_form"):

            product_options = inventory[
                "product_id"
            ].tolist()

            selected_id = st.selectbox(
                "Sélectionner un produit",
                product_options,
                format_func=lambda product_id: (
                    inventory.loc[
                        inventory["product_id"] == product_id,
                        "product_name"
                    ].iloc[0]
                    + f" ({product_id})"
                )
            )

            quantity = st.number_input(
                "Quantité à demander",
                min_value=0.1,
                value=5.0,
                step=0.5
            )

            submitted = st.form_submit_button(
                "Préparer la demande"
            )

        if submitted:

            result = prepare_restock_request(
                product_id=selected_id,
                quantity=quantity
            )

            st.success("Brouillon préparé.")
            st.code(result, language="json")

            st.info(
                "La demande reste en attente de validation. "
                "Aucune commande réelle n'est passée."
            )

        st.divider()

        st.subheader("Historique des demandes")

        requests = get_restock_requests()

        if not requests:
            st.info("Aucune demande enregistrée.")
        else:
            for request in requests:
                status = request.get("status", "UNKNOWN")
                status_labels = {
                    "PENDING_APPROVAL": "🟠 En attente de validation",
                    "APPROVED": "🟢 Approuvée",
                    "REJECTED": "🔴 Refusée"
                }
                status_label = status_labels.get(status, status)

                with st.expander(
                    f"{request.get('product_name', 'Produit')} — "
                    f"{request.get('requested_quantity', '?')} "
                    f"{request.get('unit', '')} — {status_label}"
                ):
                    st.json(request)

                    if status == "PENDING_APPROVAL":
                        st.warning(
                            "Cette demande attend une décision humaine. "
                            "Aucune commande réelle ne sera envoyée."
                        )

                        col_approve, col_reject = st.columns(2)

                        with col_approve:
                            if st.button(
                                "✅ Approuver",
                                key=f"approve_{request['request_id']}",
                                use_container_width=True
                            ):
                                try:
                                    update_restock_request_status(
                                        request["request_id"], "APPROVED"
                                    )
                                    st.success("Demande approuvée et enregistrée.")
                                    st.rerun()
                                except Exception as error:
                                    st.error(f"Impossible d'approuver la demande : {error}")

                        with col_reject:
                            if st.button(
                                "❌ Refuser",
                                key=f"reject_{request['request_id']}",
                                use_container_width=True
                            ):
                                try:
                                    update_restock_request_status(
                                        request["request_id"], "REJECTED"
                                    )
                                    st.success("Demande refusée et enregistrée.")
                                    st.rerun()
                                except Exception as error:
                                    st.error(f"Impossible de refuser la demande : {error}")
                    else:
                        st.caption(
                            "Cette demande a déjà été traitée. "
                            "Le stock n'a pas été modifié et aucune commande réelle "
                            "n'a été passée."
                        )

    except Exception as error:
        st.error(
            f"Erreur dans le module de réapprovisionnement : {error}"
        )


# ==========================================
# PIED DE PAGE
# ==========================================

st.divider()

st.caption(
    "FoodOps AI | Prototype académique | "
    "IA générative • RAG • Vision • LangGraph • MCP"
)
