"""Streamlit interface for the scraper. Run with `streamlit run streamlit_app.py`."""

from __future__ import annotations

import time
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from scraper.analysis import build_figures, category_summary, detect_price_outliers, rating_price_correlation
from scraper.books import crawl_books, list_categories
from scraper.cleaning import clean_books
from scraper.fetcher import PoliteFetcher

SAMPLE = Path(__file__).with_name("examples") / "books_full.csv"
SAMPLE_LABEL = "Hazır veri: 30 Kasım 2026'da tüm siteden toplanan 1000 kitap"
MAX_CATEGORIES = 10
MAX_PAGES = 3
DELAY = 1.0  # seconds between requests; kept fixed so the demo stays polite

st.set_page_config(page_title="Web Veri Toplama", page_icon="🕸️", layout="wide")


@st.cache_data
def load_sample() -> pd.DataFrame:
    return pd.read_csv(SAMPLE, encoding="utf-8-sig").astype({"rating": "Int64", "in_stock": bool})


@st.cache_data(ttl=24 * 3600, show_spinner="Kategoriler okunuyor…")
def fetch_categories() -> list[tuple[str, str]]:
    return list_categories(PoliteFetcher(delay=DELAY))


if "data" not in st.session_state:
    st.session_state.data = load_sample()
    st.session_state.source = SAMPLE_LABEL

st.title("Web Veri Toplama Aracı")
st.write(
    "Kazıma pratiği için hazırlanmış [books.toscrape.com](https://books.toscrape.com) sitesinden kitap verisi "
    "topluyorum, temizliyorum ve küçük bir analiz yapıyorum. Aşağıda daha önce topladığım veriyi inceleyebilir "
    "ya da birkaç kategoriyi şimdi canlı olarak tarayabilirsin."
)

# --- live scrape ----------------------------------------------------------------------------------
with st.expander("🕸️ Canlı tarama", expanded=False):
    st.caption(
        f"Siteyi yormamak için istekler arasında {DELAY:.0f} saniye bekleniyor ve `robots.txt` kontrol ediliyor. "
        f"Bu yüzden en fazla {MAX_CATEGORIES} kategori ve kategori başına {MAX_PAGES} sayfa seçilebiliyor."
    )
    try:
        categories = fetch_categories()
    except Exception as e:  # noqa: BLE001 - network errors are shown, not raised
        st.error(f"Siteye ulaşılamadı: {e}")
        categories = []

    if categories:
        names = [n for n, _ in categories]
        c1, c2 = st.columns([3, 1])
        chosen = c1.multiselect(
            "Kategoriler",
            names,
            default=[n for n in ("Travel", "Poetry", "Science") if n in names],
            max_selections=MAX_CATEGORIES,
            placeholder="Kategori seç",
        )
        pages = c2.number_input("Kategori başına sayfa", 1, MAX_PAGES, 1)
        n_requests = len(chosen) * pages + 1
        st.caption(f"Tahmini süre: en fazla ~{n_requests * DELAY:.0f} saniye ({n_requests} istek).")

        if st.button("Taramayı başlat", type="primary", disabled=not chosen):
            selected = [c for c in categories if c[0] in chosen]
            progress = st.progress(0.0, text="Başlıyor…")
            log_box = st.empty()
            lines: list[str] = []

            def on_page(i: int, total: int, name: str, page: int, n: int) -> None:
                lines.append(f"[{i}/{total}] {name}, sayfa {page}: {n} kitap")
                progress.progress(i / total, text=f"{name} taranıyor…")
                log_box.code("\n".join(lines[-8:]), language=None)

            started = time.monotonic()
            try:
                raw = [
                    b.to_dict()
                    for b in crawl_books(
                        PoliteFetcher(delay=DELAY),
                        max_pages_per_category=pages,
                        categories=selected,
                        on_page=on_page,
                    )
                ]
            except Exception as e:  # noqa: BLE001
                st.error(f"Tarama yarıda kaldı: {e}")
                st.stop()
            df = clean_books(raw)
            progress.progress(1.0, text="Bitti")
            st.session_state.data = df
            st.session_state.source = (
                f"Canlı tarama: {len(chosen)} kategori, {len(df)} kitap "
                f"({time.monotonic() - started:.0f} sn, {df.attrs.get('dropped_rows', 0)} satır temizlikte elendi)"
            )
            st.rerun()

    if st.session_state.source != SAMPLE_LABEL and st.button("Hazır veriye dön"):
        st.session_state.data = load_sample()
        st.session_state.source = SAMPLE_LABEL
        st.rerun()

# --- data -----------------------------------------------------------------------------------------
df: pd.DataFrame = st.session_state.data
st.info(st.session_state.source, icon="📦")

if df.empty:
    st.warning("Hiç veri yok.")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Kitap", len(df), border=True)
c2.metric("Kategori", df["category"].nunique(), border=True)
c3.metric("Ortalama fiyat", f"£{df['price'].mean():.2f}", border=True)
c4.metric("Medyan fiyat", f"£{df['price'].median():.2f}", border=True)

tab_data, tab_charts, tab_stats = st.tabs(["Veri", "Grafikler", "İstatistik"])

with tab_data:
    f1, f2 = st.columns([2, 1])
    cat_filter = f1.multiselect("Kategoriye göre filtrele", sorted(df["category"].unique()), placeholder="Hepsi")
    lo, hi = float(df["price"].min()), float(df["price"].max())
    price = f2.slider("Fiyat aralığı (£)", lo, hi, (lo, hi)) if lo < hi else (lo, hi)
    view = df[df["price"].between(*price)]
    if cat_filter:
        view = view[view["category"].isin(cat_filter)]
    st.dataframe(
        view[["title", "category", "price", "rating", "in_stock", "url"]],
        hide_index=True,
        use_container_width=True,
        column_config={
            "title": "Kitap",
            "category": "Kategori",
            "price": st.column_config.NumberColumn("Fiyat (£)", format="%.2f"),
            "rating": st.column_config.NumberColumn("Puan", format="%d ⭐"),
            "in_stock": "Stokta",
            "url": st.column_config.LinkColumn("Sayfa", display_text="aç"),
        },
    )
    st.download_button(
        f"{len(view)} satırı CSV olarak indir",
        view.to_csv(index=False).encode("utf-8-sig"),
        file_name="kitaplar.csv",
        mime="text/csv",
    )

with tab_charts:
    figs = build_figures(df)
    left, right = st.columns(2)
    with left:
        st.pyplot(figs["price_distribution"])
        st.pyplot(figs["price_by_rating"])
    with right:
        st.pyplot(figs["price_by_category"])
    for fig in figs.values():
        plt.close(fig)

with tab_stats:
    corr = rating_price_correlation(df)
    st.subheader("Puan ile fiyat arasında ilişki var mı?")
    if corr["spearman_rho"] is None:
        st.caption("Bunu hesaplamak için yeterli veri yok.")
    else:
        significant = corr["p_value"] is not None and corr["p_value"] < 0.05
        st.write(
            f"Spearman korelasyonu **ρ = {corr['spearman_rho']:.3f}**, p = {corr['p_value']:.3f} (n = {corr['n']}). "
            + (
                "Bu örnekte istatistiksel olarak anlamlı bir ilişki görünüyor."
                if significant
                else "Anlamlı bir ilişki görünmüyor. Sitedeki fiyatlar ve puanlar rastgele üretildiği için bu beklenen bir sonuç."
            )
        )
        st.caption("Puan 1–5 arası sıralı bir değişken olduğu için Pearson yerine Spearman sıra korelasyonunu kullandım.")

    st.subheader("Kategori özeti")
    st.dataframe(
        category_summary(df),
        use_container_width=True,
        column_config={
            "count": "Adet",
            "mean": st.column_config.NumberColumn("Ortalama", format="£%.2f"),
            "median": st.column_config.NumberColumn("Medyan", format="£%.2f"),
            "std": st.column_config.NumberColumn("Std. sapma", format="£%.2f"),
            "min": st.column_config.NumberColumn("En düşük", format="£%.2f"),
            "max": st.column_config.NumberColumn("En yüksek", format="£%.2f"),
        },
    )

    st.subheader("Kategorisine göre aykırı fiyatlar")
    st.caption("Her kategori kendi içinde IQR kuralıyla incelendi (Q1 − 1.5·IQR altı ya da Q3 + 1.5·IQR üstü). "
               "8'den az kitabı olan kategoriler atlandı.")
    outliers = detect_price_outliers(df)
    if outliers.empty:
        st.success("Aykırı fiyat bulunamadı.")
    else:
        st.dataframe(outliers[["title", "category", "price"]], hide_index=True, use_container_width=True)
