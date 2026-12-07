from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired, FileAllowed
from wtforms import SelectField, FloatField, IntegerField, SubmitField
from wtforms.validators import DataRequired, NumberRange


class UploadDatasetForm(FlaskForm):
    csv_file = FileField(
        "Manufacturing Process CSV",
        validators=[
            FileRequired(message="Please select a CSV dataset."),
            FileAllowed(["csv"], "CSV files only (.csv)."),
        ],
    )
    submit = SubmitField("Upload & Inspect Columns")


class OutlierConfigForm(FlaskForm):
    target_variable = SelectField("Process Variable (Numerical)", validators=[DataRequired()])
    group_column = SelectField("Batch / Machine ID Column", validators=[DataRequired()])
    quality_column = SelectField("Quality Label Column (Optional)")
    rule_method = SelectField(
        "Statistical Outlier Rule",
        choices=[
            ("iqr", "Tukey's Fences (IQR Multiplier)"),
            ("zscore", "Standard Z-Score (Mean & SD)"),
            ("mad", "Modified Z-Score (Median & MAD)"),
        ],
        validators=[DataRequired()],
    )
    threshold_value = FloatField(
        "Rule Threshold (e.g., 1.5 for IQR, 3.0 for Z-Score)",
        default=1.5,
        validators=[DataRequired(), NumberRange(min=0.5, max=10.0)],
    )
    window_size = IntegerField(
        "Process Window Size (for Animation)",
        default=25,
        validators=[DataRequired(), NumberRange(min=5, max=500)],
    )
    submit = SubmitField("Run Outlier Detection")