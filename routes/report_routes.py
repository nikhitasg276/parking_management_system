"""Report generation and download routes (CSV via Pandas, PDF via ReportLab)."""

from pathlib import Path
from flask import Blueprint, current_app, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user, login_required
from services.report_generator import ReportGenerator
from utils.decorators import admin_required

report_bp = Blueprint("reports", __name__)


@report_bp.route("/reports", methods=["GET"])
@login_required
@admin_required
def reports():
    """Display report generator UI and list previously generated files."""
    reports_dir = Path(current_app.config["GENERATED_REPORTS_DIR"])
    reports_dir.mkdir(parents=True, exist_ok=True)
    existing_files = sorted(
        [f.name for f in reports_dir.iterdir() if f.is_file()],
        reverse=True,
    )
    return render_template(
        "reports.html",
        report_types=ReportGenerator.REPORT_TYPES,
        existing_files=existing_files,
    )


@report_bp.route("/reports/generate", methods=["POST"])
@login_required
@admin_required
def generate_report():
    """Generate and immediately download CSV or PDF report."""
    report_type = request.form.get("report_type", "daily")
    file_format = request.form.get("file_format", "csv")
    start_date = request.form.get("start_date", "")
    end_date = request.form.get("end_date", "")

    reports_dir = Path(current_app.config["GENERATED_REPORTS_DIR"])
    generator = ReportGenerator(reports_dir=reports_dir)
    try:
        output_path = generator.generate_report(
            report_type=report_type,
            file_format=file_format,
            start_date=start_date,
            end_date=end_date,
            actor=current_user.username,
        )
        return send_from_directory(
            directory=str(output_path.parent),
            path=output_path.name,
            as_attachment=True,
        )
    except Exception as exc:
        flash(f"Failed to generate report: {exc}", "danger")
        return redirect(url_for("reports.reports"))


@report_bp.route("/reports/download/<path:filename>")
@login_required
@admin_required
def download_report(filename: str):
    """Download a previously generated report file."""
    reports_dir = Path(current_app.config["GENERATED_REPORTS_DIR"])
    return send_from_directory(directory=str(reports_dir), path=filename, as_attachment=True)
