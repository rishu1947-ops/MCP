"""Data analysis tool — statistical summary + XGBoost anomaly detection."""
from __future__ import annotations

import io
import json

import numpy as np
import pandas as pd
import structlog
from xgboost import XGBClassifier

logger = structlog.get_logger(__name__)


async def analyze_data(data_json: str, analysis_type: str = "summary") -> str:
    """
    Perform statistical analysis and anomaly detection on structured data.

    Args:
        data_json: JSON string containing either:
            - A list of records: [{"col1": val, "col2": val}, ...]
            - A dict of columns: {"col1": [v1, v2], "col2": [v1, v2]}
        analysis_type: One of:
            - "summary": descriptive statistics (default)
            - "anomaly": XGBoost isolation-forest-style anomaly detection
            - "correlation": correlation matrix for numeric columns
            - "trend": time-series trend detection (requires a 'date' column)
    """
    logger.info("data_analysis", analysis_type=analysis_type, data_len=len(data_json))

    try:
        raw = json.loads(data_json)
        df = pd.DataFrame(raw)
    except (json.JSONDecodeError, ValueError) as e:
        return f"Invalid data format: {e}. Provide a JSON list of records or dict of columns."

    if df.empty:
        return "Provided data is empty."

    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()

    if analysis_type == "summary":
        return _summary_analysis(df, numeric_cols)

    elif analysis_type == "anomaly":
        if len(numeric_cols) < 1:
            return "Anomaly detection requires at least one numeric column."
        return _anomaly_detection(df, numeric_cols)

    elif analysis_type == "correlation":
        if len(numeric_cols) < 2:
            return "Correlation requires at least two numeric columns."
        return _correlation_analysis(df, numeric_cols)

    elif analysis_type == "trend":
        return _trend_analysis(df, numeric_cols)

    else:
        return f"Unknown analysis_type: '{analysis_type}'. Choose: summary, anomaly, correlation, trend"


def _summary_analysis(df: pd.DataFrame, numeric_cols: list[str]) -> str:
    lines = [
        f"Dataset: {df.shape[0]} rows × {df.shape[1]} columns",
        f"Columns: {', '.join(df.columns.tolist())}",
        f"Missing values: {df.isnull().sum().sum()} total",
        "",
    ]

    if numeric_cols:
        stats = df[numeric_cols].describe().round(4)
        lines.append("**Descriptive Statistics (numeric columns):**")
        lines.append(stats.to_string())

    cat_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()
    if cat_cols:
        lines.append("\n**Categorical Columns:**")
        for col in cat_cols[:5]:
            vc = df[col].value_counts()
            top = ", ".join(f"{k}: {v}" for k, v in vc.head(3).items())
            lines.append(f"  {col}: {df[col].nunique()} unique | Top 3 → {top}")

    return "\n".join(lines)


def _anomaly_detection(df: pd.DataFrame, numeric_cols: list[str]) -> str:
    X = df[numeric_cols].fillna(df[numeric_cols].median())

    # Use XGBoost with synthetic labels for isolation-forest-style scoring
    # Approach: train XGBoost on real data vs uniform random noise
    rng = np.random.RandomState(42)
    n = len(X)
    synthetic = pd.DataFrame(
        rng.uniform(X.min(), X.max(), size=(n, len(numeric_cols))),
        columns=numeric_cols,
    )

    X_all = pd.concat([X, synthetic], ignore_index=True)
    y_all = np.array([0] * n + [1] * n)  # 0 = real, 1 = synthetic

    model = XGBClassifier(n_estimators=100, max_depth=4, random_state=42, verbosity=0)
    model.fit(X_all, y_all)

    # Anomaly score = probability of being "real" that's very low
    # or high probability of being synthetic
    proba = model.predict_proba(X)[:, 1]  # P(synthetic)
    threshold = np.percentile(proba, 90)
    anomaly_mask = proba >= threshold
    anomaly_count = anomaly_mask.sum()

    # Sort flagged rows by descending anomaly score before truncating — taking
    # .head(5) in original row order would silently surface borderline cases
    # sitting right at the threshold instead of the most extreme anomalies.
    anomaly_indices = np.where(anomaly_mask)[0]
    ranked_indices = anomaly_indices[np.argsort(-proba[anomaly_indices])]
    top_indices = ranked_indices[:5]

    anomaly_rows = df.iloc[top_indices].to_dict(orient="records")
    for row, idx in zip(anomaly_rows, top_indices):
        row["_anomaly_score"] = round(float(proba[idx]), 4)
    anomaly_str = json.dumps(anomaly_rows, default=str, indent=2)

    return (
        f"**Anomaly Detection Results** ({analysis_type_label('XGBoost discriminative scoring')})\n"
        f"Total rows: {n}\n"
        f"Anomaly threshold (90th percentile score): {threshold:.4f}\n"
        f"Anomalies detected: {anomaly_count} ({anomaly_count/n*100:.1f}%)\n\n"
        f"Top anomalous rows (up to 5):\n{anomaly_str}"
    )


def analysis_type_label(method: str) -> str:
    return method


def _correlation_analysis(df: pd.DataFrame, numeric_cols: list[str]) -> str:
    corr = df[numeric_cols].corr().round(3)
    strong = []
    for i, col1 in enumerate(numeric_cols):
        for col2 in numeric_cols[i + 1 :]:
            val = corr.loc[col1, col2]
            if abs(val) >= 0.7:
                direction = "positive" if val > 0 else "negative"
                strong.append(f"  {col1} ↔ {col2}: {val:.3f} ({direction})")

    lines = ["**Correlation Matrix:**", corr.to_string()]
    if strong:
        lines += ["\n**Strong correlations (|r| ≥ 0.7):**"] + strong
    else:
        lines.append("\nNo strong correlations found (|r| < 0.7 for all pairs).")

    return "\n".join(lines)


def _trend_analysis(df: pd.DataFrame, numeric_cols: list[str]) -> str:
    date_cols = [c for c in df.columns if "date" in c.lower() or "time" in c.lower()]
    if not date_cols:
        return "Trend analysis requires a column with 'date' or 'time' in its name."

    df = df.copy()
    date_col = date_cols[0]
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df = df.dropna(subset=[date_col]).sort_values(date_col)

    lines = [f"**Trend Analysis** (sorted by '{date_col}')"]
    lines.append(f"Date range: {df[date_col].min().date()} → {df[date_col].max().date()}")

    for col in numeric_cols[:4]:
        series = df[col].dropna()
        if len(series) < 3:
            continue
        x = np.arange(len(series))
        slope, intercept = np.polyfit(x, series, 1)
        direction = "↑ increasing" if slope > 0 else "↓ decreasing"
        pct_change = ((series.iloc[-1] - series.iloc[0]) / abs(series.iloc[0]) * 100) if series.iloc[0] != 0 else 0
        lines.append(
            f"  {col}: {direction} | slope={slope:.4f} | "
            f"total change={pct_change:+.1f}% | "
            f"mean={series.mean():.3f} ± {series.std():.3f}"
        )

    return "\n".join(lines)
