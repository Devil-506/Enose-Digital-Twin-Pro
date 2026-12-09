"""Streamlit dashboard: run history, response curves, model prediction.

  streamlit run dashboard.py -- --db enose.db
"""
import argparse
import os
import sys

import joblib
import pandas as pd
import streamlit as st

import db
from common import FEATURE_NAMES, FS, SENSORS

ap = argparse.ArgumentParser()
ap.add_argument("--db", default="enose.db")
ap.add_argument("--model", default="models/model.joblib")
args, _ = ap.parse_known_args(sys.argv[1:])

st.set_page_config(page_title="E-nose dashboard", layout="wide")
st.title("Electronic nose: research prototype")
st.caption("Not a medical device. Outputs are experimental and give no diagnosis.")

conn = db.connect(args.db)
runs = db.load_runs(conn)
if runs.empty:
    st.info("No runs yet. Start the simulator or the collector.")
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric("Runs stored", len(runs))
c2.metric("Subjects", runs["subject"].nunique())
c3.metric("Days", runs["day"].nunique())

st.subheader("Run history")
st.dataframe(
    runs[["run_id", "device", "subject", "day", "label", "rh_jump"]].tail(50).iloc[::-1],
    use_container_width=True,
)

st.subheader("Response curves")
run_id = st.selectbox("Run", runs["run_id"].iloc[::-1].tolist())
curves = db.load_curves(conn, run_id)
if curves:
    df = pd.DataFrame({s: 1 - pd.Series(curves[s]) for s in SENSORS})
    df.index = df.index / FS
    df.index.name = "seconds"
    st.line_chart(df)
    st.caption("Response = 1 - Rs/R0 (higher means a stronger reaction).")

if os.path.exists(args.model):
    bundle = joblib.load(args.model)
    row = runs[runs["run_id"] == run_id][FEATURE_NAMES]
    proba = bundle["model"].predict_proba(row.to_numpy())[0]
    st.subheader(f"Model prediction ({bundle['name']})")
    st.bar_chart(pd.Series(proba, index=bundle["classes"]))
    st.caption(f"Cross-validated balanced accuracy of this model: {bundle['cv_balanced_accuracy']:.2f}")
else:
    st.info("No trained model yet. Run train.py first.")
