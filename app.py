import glob
import os
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Supermarket BI Dashboard", layout="wide")
st.title("📊 Supermarket Sales BI Dashboard")
st.caption("Interactive BI Dashboard with OLAP operations, Plotly visualizations, KPIs, and CSV export.")


@st.cache_data
def load_data() -> pd.DataFrame:
    csv_files = glob.glob(os.path.join("data", "*.csv"))
    if not csv_files:
        return pd.DataFrame()
    df = pd.read_csv(csv_files[0])
    df.columns = [c.strip() for c in df.columns]
    rename_map = {
        "branch": "Branch",
        "city": "City",
        "customer_type": "Customer type",
        "gender": "Gender",
        "product_category": "Product line",
        "total_price": "Total",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns and v not in df.columns})
    # Parse date if present
    for date_col in ["Date", "date", "Order Date", "order_date"]:
        if date_col in df.columns:
            df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
            df["Month"] = df[date_col].dt.to_period("M").astype(str)
            break
    return df

df = load_data()

if df.empty:
    st.error("لم يتم العثور على ملف CSV داخل مجلد `data/`. ضعي ملف `supermarket_sales.csv` داخل `data/` ثم أعيدي تحميل الصفحة.")
    st.stop()

# Identify key columns flexibly
sales_col = next((c for c in ["Total", "Sales", "Revenue", "total", "sales"] if c in df.columns), None)
profit_col = next((c for c in ["gross income", "Gross Income", "Profit", "profit"] if c in df.columns), None)
qty_col = next((c for c in ["Quantity", "quantity"] if c in df.columns), None)
rating_col = next((c for c in ["Rating", "rating"] if c in df.columns), None)

cat_candidates = [
    c for c in ["Branch", "City", "Customer type", "Gender", "Product line", "Payment"]
    if c in df.columns
]

# Sidebar Filters (Slice & Dice)
st.sidebar.header("🎛️ Filters (Slice & Dice)")
filtered_df = df.copy()

selected_filters = {}
for col in cat_candidates[:4]:
    options = sorted(filtered_df[col].dropna().unique().tolist())
    chosen = st.sidebar.multiselect(f"Filter by {col}", options, default=options)
    selected_filters[col] = chosen
    if chosen:
        filtered_df = filtered_df[filtered_df[col].isin(chosen)]
    else:
        filtered_df = filtered_df.iloc[0:0]

# OLAP Roll-Up dimension selector
rollup_options = [c for c in ["Month", "Branch", "City", "Product line", "Customer type", "Payment", "Gender"] if c in filtered_df.columns]
rollup_dim = st.sidebar.selectbox("OLAP Roll-Up Dimension", rollup_options if rollup_options else cat_candidates)

if filtered_df.empty:
    st.warning("لا توجد بيانات مطابقة للفلاتر المختارة. اختاري قيماً أكثر من القائمة الجانبية.")
    st.stop()

# KPI Cards
st.subheader("📌 Key Performance Indicators (KPIs)")
k1, k2, k3, k4 = st.columns(4)

total_sales = filtered_df[sales_col].sum() if sales_col else len(filtered_df)
k1.metric("Total Sales", f"{total_sales:,.2f}" if sales_col else f"{total_sales:,}")

if profit_col:
    k2.metric("Gross Income", f"{filtered_df[profit_col].sum():,.2f}")
else:
    k2.metric("Filtered Rows", f"{len(filtered_df):,}")

if qty_col:
    k3.metric("Total Quantity", f"{filtered_df[qty_col].sum():,.0f}")
else:
    k3.metric("Columns Count", f"{len(filtered_df.columns)}")

if rating_col:
    k4.metric("Average Rating", f"{filtered_df[rating_col].mean():.2f} / 10")
else:
    k4.metric("Active Filters", f"{len(selected_filters)}")

st.divider()

# 3 Interactive Plotly Charts
st.subheader("📈 Interactive Visualizations (Plotly)")
c1, c2 = st.columns(2)

# Chart 1: Roll-Up bar/line chart by selected OLAP dimension
if sales_col and rollup_dim:
    rollup_df = (
        filtered_df.groupby(rollup_dim, as_index=False)[sales_col]
        .sum()
        .sort_values(sales_col, ascending=(rollup_dim == "Month"))
    )
    if rollup_dim == "Month":
        fig1 = px.line(rollup_df, x=rollup_dim, y=sales_col, markers=True, title=f"Sales Roll-Up by {rollup_dim}")
    else:
        fig1 = px.bar(rollup_df, x=rollup_dim, y=sales_col, title=f"Sales Roll-Up by {rollup_dim}")
    c1.plotly_chart(fig1, use_container_width=True)

# Chart 2: Breakdown by Product line or first categorical column
bar_cat = "Product line" if "Product line" in filtered_df.columns else (cat_candidates[0] if cat_candidates else None)
if sales_col and bar_cat:
    cat_df = filtered_df.groupby(bar_cat, as_index=False)[sales_col].sum().sort_values(sales_col, ascending=False)
    fig2 = px.bar(cat_df, x=bar_cat, y=sales_col, color=bar_cat, title=f"Sales by {bar_cat}")
    c2.plotly_chart(fig2, use_container_width=True)

# Chart 3: Scatter / Distribution chart
if sales_col and profit_col:
    color_col = "Branch" if "Branch" in filtered_df.columns else (cat_candidates[0] if cat_candidates else None)
    fig3 = px.scatter(
        filtered_df,
        x=sales_col,
        y=profit_col,
        color=color_col,
        hover_data=[c for c in ["Product line", "Payment", "Rating"] if c in filtered_df.columns],
        title=f"{profit_col} vs. {sales_col}",
    )
elif sales_col and qty_col:
    fig3 = px.scatter(filtered_df, x=qty_col, y=sales_col, title=f"{sales_col} vs. {qty_col}")
else:
    fig3 = None

if fig3 is not None:
    st.plotly_chart(fig3, use_container_width=True)

st.divider()

# Automated Insights
st.subheader("💡 Automated Insights")
insights = []
if sales_col and rollup_dim:
    grp = filtered_df.groupby(rollup_dim)[sales_col].sum()
    if not grp.empty:
        top_label = grp.idxmax()
        top_val = grp.max()
        share = (top_val / grp.sum() * 100) if grp.sum() else 0
        insights.append(f"Highest **{rollup_dim}** in total sales is **{top_label}** with **{top_val:,.2f}** ({share:.1f}% of filtered sales).")

if "Product line" in filtered_df.columns and sales_col:
    p_grp = filtered_df.groupby("Product line")[sales_col].sum()
    if not p_grp.empty:
        insights.append(f"Top-performing **Product line** is **{p_grp.idxmax()}** ({p_grp.max():,.2f}).")

if rating_col:
    insights.append(f"Average customer **Rating** across the current selection is **{filtered_df[rating_col].mean():.2f}**.")

for item in insights:
    st.markdown(f"- {item}")

# Filtered Data Preview & CSV Export
st.subheader("📋 Filtered Data & Export")
st.dataframe(filtered_df.head(50), use_container_width=True)

csv_bytes = filtered_df.to_csv(index=False).encode("utf-8")
st.download_button(
    label="⬇️ Download Filtered Data as CSV",
    data=csv_bytes,
    file_name="filtered_supermarket_sales.csv",
    mime="text/csv",
)
