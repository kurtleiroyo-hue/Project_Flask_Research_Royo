import os
import numpy as np
import pandas as pd
from flask import Flask, render_template, redirect, url_for, flash, send_file
from werkzeug.utils import secure_filename

from models import db, DatasetRecord, AnalysisRun
from forms import UploadDatasetForm, OutlierConfigForm
from Project_Flask_Research_Royo.analysis.pipeline import inspect_csv_columns, run_process_analysis

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-process-outlier-key-2026"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///process_outlier.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = "data"
app.config["OUTPUT_FOLDER"] = "outputs"

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["OUTPUT_FOLDER"], exist_ok=True)

db.init_app(app)
with app.app_context():
    db.create_all()


@app.route("/", methods=["GET", "POST"])
def index():
    upload_form = UploadDatasetForm()
    datasets = DatasetRecord.query.order_by(DatasetRecord.uploaded_at.desc()).all()

    if upload_form.validate_on_submit():
        file = upload_form.csv_file.data
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(filepath)

        df = pd.read_csv(filepath)
        record = DatasetRecord(
            filename=filename,
            filepath=filepath,
            row_count=len(df),
            col_count=len(df.columns),
        )
        db.session.add(record)
        db.session.commit()

        flash(f"Uploaded '{filename}' ({len(df)} rows). Configure your outlier rule below.", "success")
        return redirect(url_for("configure", dataset_id=record.id))

    return render_template("index.html", upload_form=upload_form, datasets=datasets)


@app.route("/load-sample")
def load_sample():
    """Generates a realistic Manufacturing Process & Waste dataset for immediate testing."""
    np.random.seed(42)
    n = 300
    batches = np.repeat([f"Batch-{i:02d}" for i in range(1, 7)], n // 6)
    temp_c = np.random.normal(185.0, 3.5, n)
    pressure_bar = np.random.normal(4.2, 0.25, n)
    waste_kg = 0.08 * temp_c + 1.5 * pressure_bar + np.random.normal(0, 0.8, n)
    moisture_pct = np.random.normal(12.0, 1.1, n)

    # Inject deliberate statistical anomalies
    outlier_indices = [14, 58, 103, 149, 211, 267, 289]
    temp_c[outlier_indices] += np.array([18.5, -16.0, 21.0, 19.2, -17.5, 22.4, 16.8])
    waste_kg[outlier_indices] += np.array([6.5, 5.2, 8.1, 7.0, 4.9, 9.3, 6.1])

    quality = np.where((temp_c > 195) | (temp_c < 174) | (waste_kg > 24.5), "Rework/Waste", "Pass")

    sample_df = pd.DataFrame({
        "Batch_ID": batches,
        "Reactor_Temp_C": np.round(temp_c, 2),
        "Line_Pressure_Bar": np.round(pressure_bar, 3),
        "Waste_Output_Kg": np.round(waste_kg, 2),
        "Moisture_Pct": np.round(moisture_pct, 2),
        "Quality_Class": quality,
    })

    filename = "sample_manufacturing_process_quality.csv"
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    sample_df.to_csv(filepath, index=False)

    record = DatasetRecord(
        filename=filename,
        filepath=filepath,
        row_count=len(sample_df),
        col_count=len(sample_df.columns),
    )
    db.session.add(record)
    db.session.commit()

    flash("Sample Manufacturing Process Quality dataset generated.", "info")
    return redirect(url_for("configure", dataset_id=record.id))


@app.route("/configure/<int:dataset_id>", methods=["GET", "POST"])
def configure(dataset_id):
    dataset = DatasetRecord.query.get_or_404(dataset_id)
    _, numeric_cols, all_cols = inspect_csv_columns(dataset.filepath)

    form = OutlierConfigForm()
    form.target_variable.choices = [(c, c) for c in numeric_cols]
    form.group_column.choices = [(c, c) for c in all_cols]
    form.quality_column.choices = [("NONE", "-- None --")] + [(c, c) for c in all_cols]

    if form.validate_on_submit():
        run = AnalysisRun(
            dataset_id=dataset.id,
            target_variable=form.target_variable.data,
            group_column=form.group_column.data,
            quality_column=form.quality_column.data,
            rule_method=form.rule_method.data,
            threshold_value=form.threshold_value.data,
            window_size=form.window_size.data,
        )
        db.session.add(run)
        db.session.commit()
        return redirect(url_for("dashboard", run_id=run.id))

    return render_template("configure.html", dataset=dataset, form=form)


@app.route("/dashboard/<int:run_id>")
def dashboard(run_id):
    run = AnalysisRun.query.get_or_404(run_id)
    dataset = run.dataset

    results = run_process_analysis(
        filepath=dataset.filepath,
        target_var=run.target_variable,
        group_col=run.group_column,
        quality_col=run.quality_column,
        method=run.rule_method,
        threshold=run.threshold_value,
        window_size=run.window_size,
        output_dir=app.config["OUTPUT_FOLDER"],
        run_id=run.id,
    )

    run.total_flagged = results["flagged_count"]
    run.flagged_percentage = results["flagged_pct"]
    run.export_csv_path = results["export_path"]
    db.session.commit()

    return render_template("dashboard.html", run=run, dataset=dataset, results=results)


@app.route("/download/<int:run_id>")
def download_flagged(run_id):
    run = AnalysisRun.query.get_or_404(run_id)
    return send_file(run.export_csv_path, as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True)