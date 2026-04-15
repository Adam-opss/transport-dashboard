import pandas as pd
import streamlit as st
import altair as alt
from pathlib import Path

st.set_page_config(page_title="Dashboard spedičnej firmy", layout="wide")

FILE_PATH = Path(__file__).with_name("Transport_Data_2025.xlsx")
SHEET_NAME = "Historical Data"


@st.cache_data
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=SHEET_NAME)

    rename_map = {
        "Číslo objednávky": "Order_ID",
        "Špeditér": "Spediter",
        "Špeditér.1": "Spediter_2",
        "Pobočka": "Pobocka",
        "Výnosy": "Revenue",
        "Výnosy-Mena": "Revenue_Currency",
        "Náklady": "Load_ID",
        "Náklady.1": "Carrier_Cost",
        "Náklady-Mena": "Cost_Currency",
        "Výdavky": "Expenses",
        "Výdavky-Mena": "Expenses_Currency",
        "Provízia": "Commission",
        "Provízia-Mena": "Commission_Currency",
        "Dopravca": "Carrier",
        "Status": "Status",
        "Etapy vyúčtovania": "Billing_Stage",
        "Nakládky": "Loading",
        "Vykládky": "Unloading",
        "Dátum vytvorenia": "Created_Date",
        "Celkový náklad [LDM]": "Load_LDM",
        "Celkový náklad [kg]": "Load_KG",
        "Km na dojazd": "Empty_KM",
        "Km s nákladom": "Loaded_KM",
        "Suma km": "Total_KM",
        "Výnosy/Suma km": "Revenue_per_Total_KM",
        "Výnosy/Km s nákladom": "Revenue_per_Loaded_KM",
    }

    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

    if "Created_Date" in df.columns:
        df["Created_Date"] = pd.to_datetime(df["Created_Date"], dayfirst=True, errors="coerce")
        df["Created_Date_Only"] = df["Created_Date"].dt.date

    numeric_cols = [
        "Revenue",
        "Carrier_Cost",
        "Expenses",
        "Commission",
        "Load_LDM",
        "Load_KG",
        "Empty_KM",
        "Loaded_KM",
        "Total_KM",
        "Revenue_per_Total_KM",
        "Revenue_per_Loaded_KM",
    ]

    for col in numeric_cols:
        if col in df.columns:
            df[col] = (
                df[col]
                .astype(str)
                .str.strip()
                .str.replace(" ", "", regex=False)
                .str.replace(",", ".", regex=False)
            )
            df[col] = df[col].replace(["nan", "None", "", "<NA>"], pd.NA)
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "Loading" in df.columns:
        df["Load_Country"] = df["Loading"].astype(str).str.extract(r"^([A-Z]{2})-LOC-")
    else:
        df["Load_Country"] = pd.NA

    if "Unloading" in df.columns:
        df["Unload_Country"] = df["Unloading"].astype(str).str.extract(r"^([A-Z]{2})-LOC-")
    else:
        df["Unload_Country"] = pd.NA

    df["Lane"] = df["Load_Country"].fillna("UNKNOWN") + " -> " + df["Unload_Country"].fillna("UNKNOWN")

    if "Created_Date" in df.columns:
        df["YearMonth"] = df["Created_Date"].dt.to_period("M").astype(str)
    else:
        df["YearMonth"] = pd.NA

    return df


def impute_revenue_tableau_logic(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    if "Revenue" not in df.columns or "Carrier_Cost" not in df.columns:
        df["Revenue_imputed"] = False
        return df

    df["Revenue_original"] = df["Revenue"]
    df["Revenue_imputed"] = False

    mask = (
        df["Revenue"].isna() &
        df["Carrier_Cost"].notna() &
        (df["Carrier_Cost"] > 0)
    )

    df.loc[mask, "Revenue"] = 74.12 + (1.1213 * df.loc[mask, "Carrier_Cost"])
    df.loc[mask, "Revenue_imputed"] = True

    return df


def calculate_margin(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    if "Revenue_original" in df.columns and "Carrier_Cost" in df.columns:
        mask = (
            df["Revenue_original"].notna() &
            df["Carrier_Cost"].notna() &
            (df["Carrier_Cost"] > 0)
        )

        df["Margin"] = pd.NA
        df.loc[mask, "Margin"] = (
            df.loc[mask, "Revenue_original"] - df.loc[mask, "Carrier_Cost"]
        )
    else:
        df["Margin"] = pd.NA

    return df


def format_number(value):
    if pd.isna(value):
        return "-"
    return f"{int(value):,}".replace(",", " ")


def format_currency(value):
    if pd.isna(value):
        return "-"
    formatted = f"{value:,.2f}"
    formatted = formatted.replace(",", "X").replace(".", ",").replace("X", " ")
    return f"{formatted} €"


def main():
    st.title("📈 Dashboard spedičnej firmy")
    st.caption("Prehľad výkonnosti objednávok, výnosov, nákladov, marže a trás")

    try:
        df = load_data(FILE_PATH)
    except FileNotFoundError:
        st.error(f"Súbor '{FILE_PATH}' nebol nájdený. Ulož ho do rovnakého priečinka ako dashboard.")
        st.stop()
    except Exception as e:
        st.error(f"Nepodarilo sa načítať dáta: {e}")
        st.stop()

    df = impute_revenue_tableau_logic(df)
    df = calculate_margin(df)

    st.sidebar.header("Filtre")

    filtered = df.copy()

    if "Created_Date_Only" in filtered.columns and filtered["Created_Date_Only"].notna().any():
        min_date = filtered["Created_Date_Only"].min()
        max_date = filtered["Created_Date_Only"].max()

        start_date = st.sidebar.date_input(
            "Dátum od",
            value=min_date,
            min_value=min_date,
            max_value=max_date,
            key="start_date_filter"
        )

        end_date = st.sidebar.date_input(
            "Dátum do",
            value=max_date,
            min_value=min_date,
            max_value=max_date,
            key="end_date_filter"
        )

        filtered = filtered[
            (filtered["Created_Date_Only"] >= start_date) &
            (filtered["Created_Date_Only"] <= end_date)
        ]

    spediter_options = sorted(filtered["Spediter"].dropna().astype(str).unique()) if "Spediter" in filtered.columns else []
    pobocka_options = sorted(filtered["Pobocka"].dropna().astype(str).unique()) if "Pobocka" in filtered.columns else []
    status_options = sorted(filtered["Status"].dropna().astype(str).unique()) if "Status" in filtered.columns else []

    selected_spediter = st.sidebar.multiselect("Špeditér", spediter_options)
    selected_pobocka = st.sidebar.multiselect("Pobočka", pobocka_options)
    selected_status = st.sidebar.multiselect("Status objednávky", status_options)

    if selected_spediter and "Spediter" in filtered.columns:
        filtered = filtered[filtered["Spediter"].astype(str).isin(selected_spediter)]

    if selected_pobocka and "Pobocka" in filtered.columns:
        filtered = filtered[filtered["Pobocka"].astype(str).isin(selected_pobocka)]

    if selected_status and "Status" in filtered.columns:
        filtered = filtered[filtered["Status"].astype(str).isin(selected_status)]

    st.subheader("Hlavné KPI")
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)

    total_revenue = filtered["Revenue"].sum(min_count=1) if "Revenue" in filtered.columns else pd.NA
    total_cost = filtered["Carrier_Cost"].sum(min_count=1) if "Carrier_Cost" in filtered.columns else pd.NA
    total_margin = filtered["Margin"].sum(min_count=1) if "Margin" in filtered.columns else pd.NA
    total_orders = filtered["Order_ID"].nunique() if "Order_ID" in filtered.columns else len(filtered)

    kpi1.metric("Celkové výnosy", format_currency(total_revenue))
    kpi2.metric("Celkové náklady", format_currency(total_cost))
    kpi3.metric("Celková marža", format_currency(total_margin))
    kpi4.metric("Počet objednávok", format_number(total_orders))

    imputed_count_filtered = int(filtered["Revenue_imputed"].sum()) if "Revenue_imputed" in filtered.columns else 0
    st.caption(
        f"Výnosy sú počítané zo všetkých filtrovaných dát. "
        f"Dopočítané riadky podľa Tableau vzorca: {imputed_count_filtered}."
    )

    left, right = st.columns((1.3, 1))

    with left:
        st.subheader("Vývoj objednávok v čase")
        if "YearMonth" in filtered.columns and filtered["YearMonth"].notna().any():
            orders_over_time = (
                filtered.groupby("YearMonth", dropna=False)
                .agg(Orders=("Order_ID", "nunique"))
                .reset_index()
                .sort_values("YearMonth")
            )

            chart = (
                alt.Chart(orders_over_time)
                .mark_line(point=True)
                .encode(
                    x=alt.X("YearMonth:N", title="Mesiac"),
                    y=alt.Y("Orders:Q", title="Počet objednávok"),
                    tooltip=["YearMonth", "Orders"]
                )
                .properties(height=320)
            )
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("Nie sú dostupné dáta pre vývoj objednávok v čase.")

    with right:
        st.subheader("Rozdelenie objednávok podľa statusu")
        if "Status" in filtered.columns and filtered["Status"].notna().any():
            status_df = (
                filtered.groupby("Status", dropna=False)
                .agg(Orders=("Order_ID", "nunique"))
                .reset_index()
                .sort_values("Orders", ascending=False)
            )

            chart = (
                alt.Chart(status_df)
                .mark_bar()
                .encode(
                    x=alt.X("Orders:Q", title="Počet objednávok"),
                    y=alt.Y("Status:N", sort="-x", title="Status"),
                    tooltip=["Status", "Orders"]
                )
                .properties(height=320)
            )
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("Nie sú dostupné statusy objednávok.")

    st.subheader("Porovnanie špeditérov alebo pobočiek")
    compare_by = st.radio(
        "Zobraziť porovnanie podľa:",
        options=["Špeditér", "Pobočka"],
        horizontal=True
    )

    if compare_by == "Špeditér":
        compare_col = "Spediter"
        compare_title = "Špeditéri"
    else:
        compare_col = "Pobocka"
        compare_title = "Pobočky"

    if compare_col in filtered.columns and filtered[compare_col].notna().any():
        comparison = (
            filtered.groupby(compare_col, dropna=False)
            .agg(
                Orders=("Order_ID", "nunique"),
                Revenue=("Revenue", "sum"),
                Margin=("Margin", "sum")
            )
            .reset_index()
            .sort_values("Orders", ascending=False)
            .head(10)
        )

        chart = (
            alt.Chart(comparison)
            .mark_bar()
            .encode(
                x=alt.X(f"{compare_col}:N", sort="-y", title=compare_title),
                y=alt.Y("Orders:Q", title="Počet objednávok"),
                tooltip=[compare_col, "Orders", "Revenue", "Margin"]
            )
            .properties(height=360)
        )
        st.altair_chart(chart, use_container_width=True)

        with st.expander("Zobraziť tabuľku porovnania"):
            st.dataframe(comparison, use_container_width=True, hide_index=True)
    else:
        st.info("Nie sú dostupné dáta pre porovnanie.")

    st.subheader("Najfrekventovanejšie trasy")
    if "Lane" in filtered.columns and filtered["Lane"].notna().any():
        lane_table = (
            filtered.groupby(["Load_Country", "Unload_Country", "Lane"], dropna=False)
            .agg(
                Orders=("Order_ID", "nunique"),
                Revenue=("Revenue", "sum"),
                Margin=("Margin", "sum")
            )
            .reset_index()
            .sort_values("Orders", ascending=False)
            .head(15)
        )

        st.dataframe(
            lane_table.rename(columns={
                "Load_Country": "Krajina nakládky",
                "Unload_Country": "Krajina vykládky",
                "Lane": "Trasa",
                "Orders": "Počet objednávok",
                "Revenue": "Výnosy",
                "Margin": "Marža",
            }),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("Nie sú dostupné dáta o trasách.")

    with st.expander("Diagnostika Tableau logiky"):
        st.write("Počet riadkov:", len(df))
        if "Revenue_original" in df.columns:
            st.write("Pôvodne vyplnené Revenue:", int(df["Revenue_original"].notna().sum()))
            st.write("Pôvodne chýbajúce Revenue:", int(df["Revenue_original"].isna().sum()))
        if "Revenue_imputed" in df.columns:
            st.write("Dopočítané Revenue podľa vzorca:", int(df["Revenue_imputed"].sum()))
        st.write("Celkový Revenue po dopočte:", format_currency(df["Revenue"].sum(min_count=1)))

    with st.expander("Zobraziť filtrované dáta"):
        st.dataframe(filtered, use_container_width=True)

    with st.expander("Náhľad dopočítaných riadkov"):
        if "Revenue_imputed" in filtered.columns and filtered["Revenue_imputed"].any():
            cols_to_show = [
                col for col in [
                    "Order_ID",
                    "Created_Date",
                    "Spediter",
                    "Pobocka",
                    "Status",
                    "Carrier_Cost",
                    "Revenue_original",
                    "Revenue",
                    "Revenue_imputed",
                    "Margin",
                ] if col in filtered.columns
            ]
            st.dataframe(
                filtered.loc[filtered["Revenue_imputed"], cols_to_show],
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("Po aktuálnych filtroch nie sú žiadne dopočítané riadky.")


if __name__ == "__main__":
    main()
