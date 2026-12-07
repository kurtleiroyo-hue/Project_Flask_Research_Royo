import os
import json
import numpy as np
import pandas as pd
import plotly
import plotly.express as px


def inspect_csv_columns(filepath):
    """Identify numeric and all columns for form dropdowns."""
    df = pd.read_csv(filepath)
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    all_cols = df.columns.tolist()
    return df, numeric_cols, all_cols


def apply_outlier_rule(series, method="iqr", threshold=1.5):
    """Flag statistical outliers using an explicit rule."""
    clean = series.dropna()

    if method == "iqr":
        q1 = clean.quantile(0.25)
        q3 = clean.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - threshold * iqr
        upper = q3 + threshold * iqr
        rule_desc = f"IQR Rule: Values less than {lower:.3f} or greater than {upper:.3f} (Q1 - {threshold}xIQR, Q3 + {threshold}xIQR)"

    elif method == "zscore":
        mean = clean.mean()
        std = clean.std(ddof=1)
        lower = mean - threshold * std
        upper = mean + threshold * std
        rule_desc = f"Z-Score Rule: |Z| greater than {threshold} (Mean={mean:.3f}, SD={std:.3f}; Bounds: [{lower:.3f}, {upper:.3f}])"

    elif method == "mad":
        median = clean.median()
        mad = np.median(np.abs(clean - median))
        scaled_mad = mad / 0.6745 if mad != 0 else 1e-9
        lower = median - threshold * scaled_mad
        upper = median + threshold * scaled_mad
        rule_desc = f"Modified Z-Score (MAD): |M_i| greater than {threshold} (Median={median:.3f}; Bounds: [{lower:.3f}, {upper:.3f}])"

    else:
        raise ValueError(f"Unsupported outlier method: {method}")

    is_outlier = (series < lower) | (series > upper)
    return is_outlier.fillna(False), lower, upper, rule_desc


def run_process_analysis(
    filepath,
    target_var,
    group_col,
    quality_col=None,
    method="iqr",
    threshold=1.5,
    window_size=25,
    output_dir="outputs",
    run_id=1,
):
    df = pd.read_csv(filepath)
    df = df.reset_index().rename(columns={"index": "Sample_Index"})

    is_outlier, lower_bound, upper_bound, rule_desc = apply_outlier_rule(
        df[target_var], method=method, threshold=threshold
    )
    df["Outlier_Flag"] = np.where(is_outlier, "Flagged Outlier", "Within Rule Bounds")
    df["Is_Outlier"] = is_outlier

    total_rows = len(df)
    flagged_count = int(is_outlier.sum())
    flagged_pct = round((flagged_count / total_rows) * 100, 2) if total_rows > 0 else 0.0

    summary_group_cols = [group_col]
    if quality_col and quality_col in df.columns and quality_col != "NONE":
        summary_group_cols.append(quality_col)

    group_summary = (
        df.groupby(summary_group_cols, dropna=False)
        .agg(
            Total_Samples=(target_var, "count"),
            Mean_Value=(target_var, "mean"),
            Median_Value=(target_var, "median"),
            Std_Dev=(target_var, "std"),
            Flagged_Count=("Is_Outlier", "sum"),
        )
        .reset_index()
    )
    group_summary["Flagged_Rate_%"] = (
        (group_summary["Flagged_Count"] / group_summary["Total_Samples"]) * 100
    ).round(2)
    group_summary = group_summary.round(3)

    color_arg = quality_col if (quality_col and quality_col in df.columns and quality_col != "NONE") else group_col
    fig_box = px.box(
        df,
        x=group_col,
        y=target_var,
        color=color_arg,
        points="outliers",
        title=f"Distribution & Statistical Outliers of {target_var} by {group_col}",
        template="plotly_white",
    )
    fig_box.add_hline(y=upper_bound, line_dash="dash", line_color="red", annotation_text="Upper Fence")
    fig_box.add_hline(y=lower_bound, line_dash="dash", line_color="red", annotation_text="Lower Fence")

    numeric_df = df.select_dtypes(include=[np.number]).drop(columns=["Sample_Index"], errors="ignore")
    corr_matrix = numeric_df.corr().round(2)
    fig_heatmap = px.imshow(
        corr_matrix,
        text_auto=True,
        color_continuous_scale="RdBu_r",
        zmin=-1,
        zmax=1,
        title="Process Variables Correlation Heatmap (Pearson r)",
        template="plotly_white",
    )

    df["Process_Window"] = (df["Sample_Index"] // window_size) + 1
    anim_df = df[df["Process_Window"] <= 30].copy()

    fig_anim = px.scatter(
        anim_df,
        x="Sample_Index",
        y=target_var,
        color="Outlier_Flag",
        color_discrete_map={"Within Rule Bounds": "#1f77b4", "Flagged Outlier": "#d62728"},
        symbol="Outlier_Flag",
        animation_frame="Process_Window",
        hover_data=[group_col] + ([quality_col] if (quality_col and quality_col != "NONE") else []),
        title=f"Animated Process Windows (Window Size = {window_size} samples)",
        template="plotly_white",
    )
    fig_anim.add_hline(y=upper_bound, line_dash="dot", line_color="crimson")
    fig_anim.add_hline(y=lower_bound, line_dash="dot", line_color="crimson")
    fig_anim.update_traces(marker=dict(size=9))

    os.makedirs(output_dir, exist_ok=True)
    export_path = os.path.join(output_dir, f"flagged_outliers_run_{run_id}.csv")
    df[df["Is_Outlier"]].to_csv(export_path, index=False)

    return {
        "rule_desc": rule_desc,
        "total_rows": total_rows,
        "flagged_count": flagged_count,
        "flagged_pct": flagged_pct,
        "lower_bound": round(float(lower_bound), 4),
        "upper_bound": round(float(upper_bound), 4),
        "group_summary": group_summary.to_dict(orient="records"),
        "group_columns": group_summary.columns.tolist(),
        "flagged_preview": df[df["Is_Outlier"]].head(25).to_dict(orient="records"),
        "preview_columns": [col for col in df.columns if col not in ("Is_Outlier", "Process_Window")][:8],
        "box_json": json.dumps(fig_box, cls=plotly.utils.PlotlyJSONEncoder),
        "heatmap_json": json.dumps(fig_heatmap, cls=plotly.utils.PlotlyJSONEncoder),
        "anim_json": json.dumps(fig_anim, cls=plotly.utils.PlotlyJSONEncoder),
        "export_path": export_path,
    }