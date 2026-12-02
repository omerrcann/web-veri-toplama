"""Descriptive statistics, a rating/price correlation test and charts."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no display needed
import matplotlib.pyplot as plt
import pandas as pd
from scipy.stats import spearmanr


def category_summary(df: pd.DataFrame) -> pd.DataFrame:
    out = (
        df.groupby("category")["price"]
        .agg(count="count", mean="mean", median="median", std="std", min="min", max="max")
        .round(2)
        .sort_values("count", ascending=False)
    )
    return out


def rating_price_correlation(df: pd.DataFrame) -> dict:
    """Spearman rank correlation between star rating and price.

    Spearman fits better than Pearson here: rating is ordinal (1-5), not interval.
    """
    data = df[["rating", "price"]].dropna().astype(float)
    if len(data) < 3:
        return {"n": len(data), "spearman_rho": None, "p_value": None}
    rho, p = spearmanr(data["rating"], data["price"])
    return {
        "n": len(data),
        "spearman_rho": round(float(rho), 4) if pd.notna(rho) else None,
        "p_value": round(float(p), 4) if pd.notna(p) else None,
    }


def detect_price_outliers(df: pd.DataFrame, k: float = 1.5) -> pd.DataFrame:
    """Tukey's IQR rule, applied within each category."""

    def _flag(group: pd.DataFrame) -> pd.DataFrame:
        q1, q3 = group["price"].quantile([0.25, 0.75])
        iqr = q3 - q1
        return group[(group["price"] < q1 - k * iqr) | (group["price"] > q3 + k * iqr)]

    big = df.groupby("category").filter(lambda g: len(g) >= 8)  # IQR is meaningless on tiny groups
    if big.empty:
        return big
    return big.groupby("category", group_keys=False)[big.columns.tolist()].apply(_flag)


def build_figures(df: pd.DataFrame) -> dict[str, plt.Figure]:
    """Charts as Matplotlib figures (used by both the report and the Streamlit app)."""
    figs: dict[str, plt.Figure] = {}

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(df["price"].dropna(), bins=30, color="#d9558b", edgecolor="white")
    ax.set(title="Fiyat dağılımı", xlabel="Fiyat (£)", ylabel="Ürün sayısı")
    fig.tight_layout()
    figs["price_distribution"] = fig

    top = df["category"].value_counts().head(12).index
    subset = df[df["category"].isin(top)]
    order = subset.groupby("category")["price"].median().sort_values().index
    fig, ax = plt.subplots(figsize=(9, max(2.5, 0.42 * len(order) + 1)))
    ax.boxplot([subset.loc[subset["category"] == c, "price"].dropna() for c in order], orientation="horizontal")
    ax.set_yticks(range(1, len(order) + 1), labels=list(order))
    ax.set(title=f"Kategoriye göre fiyat (en kalabalık {len(order)} kategori)", xlabel="Fiyat (£)")
    fig.tight_layout()
    figs["price_by_category"] = fig

    fig, ax = plt.subplots(figsize=(6, 4))
    by_rating = df.dropna(subset=["rating"]).groupby("rating")["price"].mean()
    ax.bar(by_rating.index.astype(int).astype(str), by_rating.values, color="#d9558b")
    ax.set(title="Yıldız puanına göre ortalama fiyat", xlabel="Puan", ylabel="Ortalama fiyat (£)")
    fig.tight_layout()
    figs["price_by_rating"] = fig

    return figs


def make_charts(df: pd.DataFrame, out_dir: str | Path) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, fig in build_figures(df).items():
        paths.append(out_dir / f"{name}.png")
        fig.savefig(paths[-1], dpi=120)
        plt.close(fig)
    return paths


def write_report(df: pd.DataFrame, changes: pd.DataFrame, out_dir: str | Path) -> Path:
    """Markdown report with the numbers and the charts."""
    out_dir = Path(out_dir)
    charts = make_charts(df, out_dir)
    summary = category_summary(df)
    corr = rating_price_correlation(df)
    outliers = detect_price_outliers(df)

    lines = [
        "# Veri Toplama Raporu",
        "",
        f"- Ürün sayısı: **{len(df)}**",
        f"- Kategori sayısı: **{df['category'].nunique()}**",
        f"- Stokta olan: **{int(df['in_stock'].sum())}**",
        f"- Fiyat: ortalama **£{df['price'].mean():.2f}**, medyan **£{df['price'].median():.2f}**, "
        f"std **£{df['price'].std():.2f}**",
        f"- Puan–fiyat Spearman korelasyonu: **ρ = {corr['spearman_rho']}**, p = {corr['p_value']} (n = {corr['n']})",
        "",
        "## Kategori özeti (ilk 15)",
        "",
        summary.head(15).to_markdown(),
        "",
        f"## Kategori içi aykırı fiyatlar (IQR kuralı): {len(outliers)} ürün",
        "",
        outliers[["title", "category", "price"]].head(10).to_markdown(index=False) if len(outliers) else "_Yok_",
        "",
        f"## Son iki çalıştırma arasındaki fiyat değişimleri: {len(changes)} ürün",
        "",
        changes.head(20).to_markdown(index=False) if len(changes) else "_Değişim yok (ya da tek çalıştırma var)._",
        "",
        "## Grafikler",
        "",
        *[f"![{p.stem}]({p.name})" for p in charts],
        "",
    ]
    path = out_dir / "report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
