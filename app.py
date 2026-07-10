import re
import xml.etree.ElementTree as ET
import pandas as pd
import requests
import streamlit as st

# --- НАСТРОЙКИ СТРАНИЦЫ STREAMLIT ---
st.set_page_config(
    page_title="App Store Reviews Downloader", page_icon="📱", layout="centered"
)


def extract_app_id(url):
    """Извлекает ID приложения из ссылки App Store."""
    match = re.search(r"id(\d+)", url)
    if match:
        return match.group(1)
    else:
        raise ValueError(
            "Не удалось найти ID приложения в ссылке. Проверьте формат URL."
        )


def fetch_reviews(app_id, country, sort_by):
    """Делает запрос к Apple RSS API и возвращает список словарей с отзывами."""
    reviews_list = []
    namespaces = {
        "atom": "http://www.w3.org/2005/Atom",
        "im": "http://itunes.apple.com/rss",
    }

    # Создаем индикатор прогресса в Streamlit для наглядности
    status_text = st.empty()

    for page in range(1, 11):
        status_text.text(f"Парсинг {sort_by}: страница {page} из 10...")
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

        except requests.exceptions.RequestException as e:
            st.warning(f"Ошибка сети на странице {page}: {e}")
            break

    status_text.empty()  # Очищаем текст статуса
    return reviews_list


# --- ИНТЕРФЕЙС ПРИЛОЖЕНИЯ ---
st.title("📱 Сборщик отзывов из App Store (Германия)")
st.write(
    "Вставьте ссылку на приложение ниже, чтобы собрать до 1000 отзывов (500 свежих + 500 полезных)."
)

# Поле ввода ссылки (по умолчанию стоит Duolingo)
default_url = (
    "https://apps.apple.com/de/app/duolingo-sprachen-und-schach/id570060128"
)
app_store_url = st.text_input(
    "Ссылка на приложение в App Store:", value=default_url
)
country = "de"  # Жестко заданная страна

if st.button("Собрать отзывы", type="primary"):
    try:
        # 1. Извлечение ID
        app_id = extract_app_id(app_store_url)
        st.info(f"Определен ID приложения: **{app_id}**")

        # 2. Сбор данных
        with st.spinner("Загрузка данных из Apple API..."):
            recent_reviews = fetch_reviews(app_id, country, "mostRecent")
            helpful_reviews = fetch_reviews(app_id, country, "mostHelpful")

        # 3. Создание DataFrame
        df_recent = pd.DataFrame(recent_reviews)
        df_helpful = pd.DataFrame(helpful_reviews)

        df_all = pd.concat([df_recent, df_helpful], ignore_index=True)

        if df_all.empty:
            st.error(
                "Отзывы не найдены. Возможно, у приложения нет отзывов в этом регионе."
            )
        else:
            # 4. Удаление дубликатов
            df_unique = df_all.drop_duplicates(
                subset=["id"], keep="first"
            ).copy()

            # Порядок колонок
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

            # 5. Вывод статистики на экран
            st.success("Сбор отзывов успешно завершен!")

            col1, col2, col3 = st.columns(3)
            col1.metric("Свежих отзывов", len(df_recent))
            col2.metric("Полезных отзывов", len(df_helpful))
            col3.metric("Итого уникальных", len(df_unique))

            # Показываем превью данных (первые 5 строк)
            st.write("### Предпросмотр данных")
            st.dataframe(df_unique.head())

            # Конвертируем DataFrame в CSV для скачивания (с сохранением умлаутов)
            csv_data = df_unique.to_csv(index=False, encoding="utf-8-sig")

            # 6. Кнопка скачивания
            st.download_button(
                label="📥 Скачать CSV-файл",
                data=csv_data,
                file_name="app_reviews_de.csv",
                mime="text/csv",
            )

    except ValueError as ve:
        st.error(f"Ошибка валидации ссылки: {ve}")
    except Exception as e:
        st.error(f"Произошла ошибка: {e}")
