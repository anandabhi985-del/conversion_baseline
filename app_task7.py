"""
Pay-per-Application — Conversion Baseline Live Dashboard (Task 7)
-----------------------------------------------------------------
Run with:  streamlit run app_task7.py

Built so every number is explainable on the spot: each metric card has
a caption naming its source event(s). Includes the reconciliation panel
(money taken, no application delivered) and data-quality/freshness
checks the study guide requires — this is what turns "looks done" into
"is done".
"""

import streamlit as st
import pandas as pd
from datetime import datetime

from conversion_baseline import (
    load_data, compute_conversion_baseline, find_money_at_risk,
    data_quality_report, freshness_check
)

st.set_page_config(page_title="PlaceMux — Conversion Baseline", layout="wide")

st.title("PlaceMux — Pay-per-Application Conversion Baseline")
st.caption("Monetization (Payments) · Task 7 · Live decision-grade view")

data = load_data("pay_per_application_events.csv")
baseline = compute_conversion_baseline(data)
at_risk = find_money_at_risk(data)
dq = data_quality_report(data)
fresh = freshness_check(data, now=data["timestamp"].max())

# ---- Freshness banner ----
if fresh["status"] == "STALE":
    st.error(f"⚠️ Data is STALE — latest event was {fresh['age_minutes']} minutes ago ({fresh['latest_event_timestamp']}). Pipeline may be broken.")
else:
    st.success(f"✅ Data is FRESH — latest event {fresh['age_minutes']} min ago ({fresh['latest_event_timestamp']})")

st.divider()

# ---- Core funnel metrics ----
st.subheader("Conversion baseline")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Apply started", baseline["apply_started"])
c1.caption("Source: `apply_started` events")
c2.metric("Payment succeeded", baseline["payment_succeeded"])
c2.caption("Source: `payment_succeeded` events from gateway")
c3.metric("Application submitted", baseline["application_submitted"])
c3.caption("Source: `application_submitted` events")
c4.metric("Conversion baseline", f"{baseline['conversion_baseline_%']}%")
c4.caption("submitted ÷ started — the number that answers 'is pay-per-apply working'")

c5, c6, c7 = st.columns(3)
c5.metric("Payment success rate", f"{baseline['payment_success_rate_%']}%")
c5.caption("succeeded ÷ initiated — decision: investigate gateway if this drops")
c6.metric("Post-payment completion", f"{baseline['post_payment_completion_rate_%']}%")
c6.caption("submitted ÷ succeeded — should be ~100%. Below that = money-at-risk bug")
c7.metric("Abandoned before payment", baseline["abandoned_before_payment"])
c7.caption("started but never reached payment_initiated")

st.divider()

# ---- Reconciliation: the money-at-risk panel ----
st.subheader("⚠️ Reconciliation: payment succeeded, application never submitted")
st.caption("This must be zero or fully explained. It is real money collected with nothing delivered — "
           "the single most important check in this dashboard.")
if at_risk.empty:
    st.success("None found in current data. Reconciliation clean.")
else:
    st.error(f"{len(at_risk)} case(s) found — student paid but got no application on record.")
    st.dataframe(at_risk.reset_index(drop=True))

st.divider()

# ---- Data quality ----
st.subheader("Data quality checks")
dqc1, dqc2, dqc3 = st.columns(3)
dqc1.metric("Duplicate application_submitted events", len(dq["duplicate_application_submitted"]))
dqc2.metric("Payment events missing amount", dq["payment_events_missing_amount"])
dqc3.metric("Payment events missing payment_id", dq["payment_events_missing_payment_id"])

if dq["duplicate_application_submitted"]:
    st.warning(f"Duplicate submissions: {dq['duplicate_application_submitted']} — check for double-fire on retry/resubmit.")

st.divider()

# ---- Funnel chart ----
st.subheader("Funnel")
funnel_df = pd.DataFrame({
    "stage": ["Apply Started", "Payment Initiated", "Payment Succeeded", "Application Submitted"],
    "count": [baseline["apply_started"], baseline["payment_initiated"],
              baseline["payment_succeeded"], baseline["application_submitted"]],
})
st.bar_chart(funnel_df.set_index("stage"))

st.divider()
st.caption(
    "Mode: TEST DATA — sample events, not live gateway. Before this counts as real for the founder demo, "
    "swap `load_data()` to query actual payment_succeeded/payment_failed webhook events and real "
    "application_submitted events from the product DB, in test-mode with real (even if tiny) transactions."
)
