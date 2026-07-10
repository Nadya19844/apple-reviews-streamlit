import re
import xml.etree.ElementTree as ET
import pandas as pd
import requests
import streamlit as st

# --- SEITENEINSTELLUNGEN ---
st.set_page_config(
    page_title="App Store Rezensionen Extractor",
    page_icon="📊",
    layout="wide",
)

# --- BENUTZERDEFINIERTES STYLING (CSS) ---
st.markdown(
    """
    <style>
    .main-title {
        font-size: 2.5rem;
        font-weight: 700;
        color: #1E293B;
        margin-bottom: 0.5rem;
    }
    .sub-title {
        font-size: 1.1rem;
        color: #64748B;
        margin-bottom: 2rem;
    }
    div[data-testid="stMetricValue"] {
        font-size: 2rem;
        font-weight: 600;
        color: #0F172A;
    }
    </style>
""",
    unsafe_allow_html=True,
)


def extract_app_id(url):
    match = re.search(r"id(\d+)", url)
    if match:
        return match.group(1)
    else:
        raise ValueError("Ungültige URL. Die App-ID konnte nicht extrahiert werden.")


def fetch_reviews(app_id, country, sort_by, progress_bar, status_text, start_prog, end_prog):
    reviews_list = []
    namespaces = {
        "atom": "http://www.w3.org/2005/Atom",
        "im": "http://itunes.apple.com/rss",
    }

    for page in range(1, 11):
        current_prog = start_prog + (end_prog - start_prog) * (page / 10)
        progress_bar.progress(min(current_prog, 1.0))
        
        sort_label = "Neueste" if sort_by == "mostRecent" else "Nützlichste"
        status_text.text(f"Lade {sort_label}: Seite {page}/10...")

        url = f"https://itunes.apple.com/{country}/rss/customerreviews/page={page}/id={app_id}/sortBy={sort_by}/xml"

        try:
            response = requests.get(url, timeout=10)
            if response.status_code != 200:
                break

            root = ET.fromstring(response.content)
            entries = root.findall("atom:entry", namespaces)

            if not entries:
                break

            for entry in entries:
                if entry.find("atom:id", namespaces).text.endswith("id" + app_id):
                    continue

                try:
                    review_id = entry.find("atom:id", namespaces).text
                    date = entry.find("atom:updated", namespaces).text
                    rating = int(entry.find("im:rating", namespaces).text)
                    title = entry.find("atom:title", namespaces).text
                    review_text = entry.find(
                        "atom:content[@type='text']", namespaces
                    ).text
                    author = entry.find(
                        "atom:author/atom:name", namespaces
                    ).text

                    reviews_list.append(
                        {
                            "id": review_id,
                            "date": date,
                            "rating": rating,
                            "title": title,
                            "review": review_text,
                            "author": author,
                            "sort_type": (
                                "most_recent"
                                if sort_by == "mostRecent"
                                else "most_helpful"
                            ),
                        }
                    )
                except AttributeError:
                    continue
        except Exception:
            break

    return reviews_list


# --- SEITENLEISTE (SIDEBAR) ---
with st.sidebar:
    st.image(
        "https://img.icons8.com/fluent/100/000000/apple-app-store--v1.png",
        width=80,
    )
    st.header("Einstellungen")
    country = st.selectbox(
        "Region (Land)",
        options=["de"],
        format_func=lambda x: "🇩🇪 Deutschland (de)",
    )
    st.markdown("---")
    st.markdown(
        "**Apple API-Limit:**\nMaximal 500 neueste + 500 nützlichste Rezensionen."
    )

# --- HAUPTINHALT ---
st.markdown(
    '<div class="main-title">📊 App Store Rezensionen-Extractor</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="sub-title">Ein modernes Tool zum Exportieren und Analysieren von App-Bewertungen</div>',
    unsafe_allow_html=True,
)

# Container für die URL-Eingabe
with st.container():
    default_url = (
        "https://apps.apple.com/de/app/duolingo-sprachen-und-schach/id570060128"
    )
    app_store_url = st.text_input(
        "Geben Sie den vollständigen App Store-Link ein:",
        value=default_url,
        placeholder="https://apps.apple.com/...",
    )

    st.markdown("<br>", unsafe_allow_html=True)
    start_button = st.button("🚀 Rezensionen sammeln", type="primary")

if start_button:
    try:
        app_id = extract_app_id(app_store_url)

        # Ladeanimationen
        progress_bar = st.progress(0.0)
        status_text = st.empty()

        recent_reviews = fetch_reviews(
            app_id, country, "mostRecent", progress_bar, status_text, 0.0, 0.5
        )
        helpful_reviews = fetch_reviews(
            app_id, country, "mostHelpful", progress_bar, status_text, 0.5, 1.0
        )

        progress_bar.empty()
        status_text.empty()

        df_recent = pd.DataFrame(recent_reviews)
        df_helpful = pd.DataFrame(helpful_reviews)
        df_all = pd.concat([df_recent, df_helpful], ignore_index=True)

        if df_all.empty:
            st.error("Keine Rezensionen gefunden. Bitte überprüfen Sie den Link.")
        else:
            df_unique = df_all.drop_duplicates(
                subset=["id"], keep="first"
            ).copy()
            columns_order = [
                "id",
                "date",
                "rating",
                "title",
                "review",
                "author",
                "sort_type",
            ]
            df_unique = df_unique[columns_order]

            # Metriken (Statistik)
            st.markdown("### Analyse-Ergebnisse")
            m1, m2, m3 = st.columns(3)
            with m1:
                st.info("🕒 Neueste Rezensionen")
                st.metric(label="Gefunden", value=f"{len(df_recent)} Stk.")
            with m2:
                st.info("💡 Nützlichste Rezensionen")
                st.metric(label="Gefunden", value=f"{len(df_helpful)} Stk.")
            with m3:
                st.success("🎯 Gesamt (ohne Duplikate)")
                st.metric(label="Einzigartig", value=f"{len(df_unique)} Stk.")

            # CSV-Konvertierung
            csv_data = df_unique.to_csv(index=False, encoding="utf-8-sig")

            st.markdown("<br>", unsafe_allow_html=True)
            st.download_button(
                label="📥 Bereinigte CSV-Datei herunterladen",
                data=csv_data,
                file_name=f"app_rezensionen_{app_id}_{country}.csv",
                mime="text/csv",
                use_container_width=True,
            )

            st.markdown("### Vorschau der gesammelten Daten")
            st.dataframe(df_unique, use_container_width=True)

    except ValueError as ve:
        st.error(f"Fehler: {ve}")
    except Exception as e:
        st.error(f"Ein unerwarteter Fehler ist aufgetreten: {e}")
