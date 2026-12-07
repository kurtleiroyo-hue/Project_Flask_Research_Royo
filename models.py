from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class DatasetRecord(db.Model):
    __tablename__ = "datasets"

    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    filepath = db.Column(db.String(500), nullable=False)
    row_count = db.Column(db.Integer, nullable=False)
    col_count = db.Column(db.Integer, nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    runs = db.relationship("AnalysisRun", backref="dataset", lazy=True, cascade="all, delete-orphan")


class AnalysisRun(db.Model):
    __tablename__ = "analysis_runs"

    id = db.Column(db.Integer, primary_key=True)
    dataset_id = db.Column(db.Integer, db.ForeignKey("datasets.id"), nullable=False)
    target_variable = db.Column(db.String(120), nullable=False)
    group_column = db.Column(db.String(120), nullable=False)       # Batch ID or Machine ID
    quality_column = db.Column(db.String(120), nullable=True)      # Optional Quality Label
    rule_method = db.Column(db.String(50), nullable=False)         # 'iqr', 'zscore', 'mad'
    threshold_value = db.Column(db.Float, nullable=False)
    window_size = db.Column(db.Integer, default=20)
    total_flagged = db.Column(db.Integer, default=0)
    flagged_percentage = db.Column(db.Float, default=0.0)
    export_csv_path = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)