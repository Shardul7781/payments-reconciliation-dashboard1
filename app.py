import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

st.set_page_config(page_title="Reconciliation Dashboard", layout="wide")

st.title("💳 Payments Reconciliation Dashboard")

# -------------------------
# Upload Section
# -------------------------
st.sidebar.header("Upload CSV Files")
platform_file = st.sidebar.file_uploader("Upload Platform CSV", type=["csv"])
bank_file = st.sidebar.file_uploader("Upload Bank CSV", type=["csv"])

# -------------------------
# Generate fallback data
# -------------------------
def generate_data():
    np.random.seed(42)
    n = 100
    base_date = datetime(2024, 1, 1)

    platform = pd.DataFrame({
        "transaction_id": [f"TXN{i}" for i in range(n)],
        "amount": np.round(np.random.uniform(10, 500, n), 2),
        "timestamp": [base_date + timedelta(days=np.random.randint(0, 30)) for _ in range(n)],
        "type": "payment"
    })

    refund = pd.DataFrame([{
        "transaction_id": "TXN_REFUND_1",
        "original_txn_id": "TXN_UNKNOWN",
        "amount": -50.00,
        "timestamp": datetime(2024, 1, 15),
        "type": "refund"
    }])

    platform = pd.concat([platform, refund], ignore_index=True)

    late_txn = pd.DataFrame([{
        "transaction_id": "TXN_LATE",
        "amount": 120.00,
        "timestamp": datetime(2024, 1, 31),
        "type": "payment"
    }])

    platform = pd.concat([platform, late_txn], ignore_index=True)

    bank = platform.copy()
    bank["timestamp"] = bank["timestamp"] + pd.to_timedelta(
        np.random.randint(1, 3, len(bank)), unit="D"
    )

    bank = bank[bank["transaction_id"] != "TXN_LATE"]

    duplicate = bank.iloc[5:6].copy()
    bank = pd.concat([bank, duplicate], ignore_index=True)

    bank.loc[0, "amount"] += 0.03
    bank.loc[1, "amount"] -= 0.02

    return platform, bank

# -------------------------
# Load Data
# -------------------------
if platform_file and bank_file:
    platform = pd.read_csv(platform_file, parse_dates=["timestamp"])
    bank = pd.read_csv(bank_file, parse_dates=["timestamp"])
    st.success("CSV files uploaded successfully")
else:
    st.warning("Using sample generated data")
    platform, bank = generate_data()

# -------------------------
# Filters
# -------------------------
st.sidebar.header("Filters")
start_date = st.sidebar.date_input("Start Date", platform["timestamp"].min())
end_date = st.sidebar.date_input("End Date", platform["timestamp"].max())
txn_type = st.sidebar.selectbox("Transaction Type", ["All", "payment", "refund"])

platform_filtered = platform[(platform["timestamp"] >= pd.to_datetime(start_date)) &
                             (platform["timestamp"] <= pd.to_datetime(end_date))]

bank_filtered = bank[(bank["timestamp"] >= pd.to_datetime(start_date)) &
                     (bank["timestamp"] <= pd.to_datetime(end_date))]

if txn_type != "All":
    platform_filtered = platform_filtered[platform_filtered["type"] == txn_type]

# -------------------------
# Reconciliation
# -------------------------
missing = platform_filtered[~platform_filtered["transaction_id"].isin(bank_filtered["transaction_id"])]
extra = bank_filtered[~bank_filtered["transaction_id"].isin(platform_filtered["transaction_id"])]
duplicates = bank_filtered[bank_filtered.duplicated("transaction_id", keep=False)]

refunds = platform_filtered[platform_filtered["type"] == "refund"]
orphan_refunds = refunds[
    ~refunds.get("original_txn_id", pd.Series()).isin(platform["transaction_id"])
]

platform_total = platform_filtered["amount"].sum()
bank_total = bank_filtered["amount"].sum()
diff = round(platform_total - bank_total, 2)

# -------------------------
# Metrics
# -------------------------
col1, col2, col3 = st.columns(3)
col1.metric("Platform Total", f"₹{platform_total:,.2f}")
col2.metric("Bank Total", f"₹{bank_total:,.2f}")
col3.metric("Difference", f"₹{diff:,.2f}")

st.markdown("---")

# -------------------------
# Charts
# -------------------------
st.subheader("📈 Daily Totals Comparison")

platform_daily = platform_filtered.groupby(platform_filtered["timestamp"].dt.date)["amount"].sum()
bank_daily = bank_filtered.groupby(bank_filtered["timestamp"].dt.date)["amount"].sum()

chart_df = pd.DataFrame({
    "Platform": platform_daily,
    "Bank": bank_daily
}).fillna(0)

st.line_chart(chart_df)

# -------------------------
# Tables
# -------------------------
st.subheader("🚨 Missing Settlements")
st.dataframe(missing)

st.subheader("➕ Extra Settlements")
st.dataframe(extra)

st.subheader("🔁 Duplicate Records")
st.dataframe(duplicates)

st.subheader("💸 Orphan Refunds")
st.dataframe(orphan_refunds)

# -------------------------
# Download Reports
# -------------------------
st.subheader("⬇️ Download Reports")

def to_csv(df):
    return df.to_csv(index=False).encode('utf-8')

st.download_button("Download Missing Settlements", to_csv(missing), "missing.csv")
st.download_button("Download Duplicates", to_csv(duplicates), "duplicates.csv")
st.download_button("Download Orphan Refunds", to_csv(orphan_refunds), "refunds.csv")

# -------------------------
# Explain Section
# -------------------------
st.subheader("🤖 Explain Discrepancy")

if st.button("Explain Difference"):
    explanation = f"""
    Total mismatch of ₹{diff} detected.

    Possible reasons:
    - Transactions settled in next month (timing issue)
    - Duplicate entries inflating bank total
    - Small rounding differences accumulating
    - Invalid refunds without matching originals
    """
    st.info(explanation)

# -------------------------
# Raw Data
# -------------------------
st.subheader("📊 Raw Data Preview")

tab1, tab2 = st.tabs(["Platform", "Bank"])

with tab1:
    st.dataframe(platform_filtered)

with tab2:
    st.dataframe(bank_filtered)
