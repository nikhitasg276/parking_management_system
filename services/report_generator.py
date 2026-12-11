"""ReportGenerator: Downloadable CSV (Pandas) and PDF (ReportLab + Matplotlib/Seaborn) reports."""

import io
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Tuple
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from config import Config
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.payment import Payment
from models.reservation import Reservation
from services.base_service import BaseService
from services.data_preprocessor import DataPreprocessor
from services.parking_analytics import ParkingAnalyticsEngine


class BaseReportExporter(ABC):
    """Abstract base class demonstrating polymorphism across report export formats."""

    @abstractmethod
    def export(self, title: str, df: pd.DataFrame, summary: Dict[str, str], output_path: Path) -> Path:
        """Write report to output_path and return Path."""


class CSVReportExporter(BaseReportExporter):
    """Exports structured DataFrames to UTF-8 CSV via Pandas."""

    def export(self, title: str, df: pd.DataFrame, summary: Dict[str, str], output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_path, index=False, encoding="utf-8-sig")
        return output_path


class PDFReportExporter(BaseReportExporter):
    """Exports styled PDF reports using ReportLab with embedded Matplotlib/Seaborn charts."""

    def __init__(self, chart_buffer: io.BytesIO | None = None):
        self._chart_buffer = chart_buffer

    def export(self, title: str, df: pd.DataFrame, summary: Dict[str, str], output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=A4,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#0F2447"),
            spaceAfter=6,
        )
        subtitle_style = ParagraphStyle(
            "ReportSub",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.HexColor("#475569"),
            spaceAfter=14,
        )
        section_style = ParagraphStyle(
            "SectionHdr",
            parent=styles["Heading2"],
            fontSize=12,
            textColor=colors.HexColor("#0D9488"),
            spaceBefore=10,
            spaceAfter=6,
        )

        story = [
            Paragraph(title, title_style),
            Paragraph(
                f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
                "Smart Parking Management & Vehicle Monitoring System",
                subtitle_style,
            ),
            Paragraph("Executive Summary", section_style),
        ]

        # Summary key-value table
        summary_rows = [["Metric", "Value"]] + [[str(k), str(v)] for k, v in summary.items()]
        summary_table = Table(summary_rows, colWidths=[2.8 * inch, 4.2 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2447")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.HexColor("#F1F5F9")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(summary_table)
        story.append(Spacer(1, 14))

        if self._chart_buffer:
            story.append(Paragraph("Statistical Visualization", section_style))
            self._chart_buffer.seek(0)
            story.append(Image(self._chart_buffer, width=6.6 * inch, height=2.6 * inch))
            story.append(Spacer(1, 12))

        story.append(Paragraph("Detailed Records", section_style))
        if df.empty:
            story.append(Paragraph("No records found for the selected criteria.", styles["Normal"]))
        else:
            trimmed = df.head(40).fillna("-")
            headers = [str(c).replace("_", " ").title() for c in trimmed.columns[:7]]
            rows = [headers] + [
                [str(val)[:24] for val in row[:7]] for row in trimmed.itertuples(index=False, name=None)
            ]
            col_w = (7.2 * inch) / max(1, len(headers))
            data_table = Table(rows, colWidths=[col_w] * len(headers), repeatRows=1)
            data_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                        ("PADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(data_table)
            if len(df) > 40:
                story.append(Spacer(1, 6))
                story.append(
                    Paragraph(
                        f"Showing top 40 of {len(df)} records. Download CSV for full dataset.",
                        subtitle_style,
                    )
                )

        doc.build(story)
        return output_path


class ReportGenerator(BaseService):
    """Generates Daily, Weekly, Monthly, Traffic, Occupancy, Revenue, Reservation, Payment, and Utilization reports."""

    REPORT_TYPES = {
        "daily": "Daily Parking Report",
        "weekly": "Weekly Parking Report",
        "monthly": "Monthly Parking Report",
        "traffic": "Vehicle Entry & Exit Report",
        "occupancy": "Parking Occupancy Report",
        "revenue": "Parking Revenue Report",
        "reservations": "Reservation Report",
        "payments": "Payment Transactions Report",
        "utilization": "Parking Slot Utilization Report",
    }

    def __init__(self, reports_dir: Path | None = None):
        super().__init__()
        self._reports_dir = reports_dir or Config.GENERATED_REPORTS_DIR
        self._preprocessor = DataPreprocessor()
        self._analytics = ParkingAnalyticsEngine(self._preprocessor)

    def _resolve_date_range(
        self, report_type: str, start_date: str = "", end_date: str = ""
    ) -> Tuple[datetime, datetime]:
        now = datetime.now()
        if start_date and end_date:
            s_dt = datetime.strptime(start_date, "%Y-%m-%d")
            e_dt = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
            return s_dt, e_dt
        if report_type == "daily":
            s_dt = now.replace(hour=0, minute=0, second=0, microsecond=0)
            return s_dt, now + timedelta(days=1)
        if report_type == "weekly":
            return now - timedelta(days=7), now + timedelta(days=1)
        if report_type == "monthly":
            return now - timedelta(days=30), now + timedelta(days=1)
        return now - timedelta(days=90), now + timedelta(days=1)

    def _build_chart_image(self, report_type: str, analytics_data: dict) -> io.BytesIO:
        """Render a crisp Matplotlib/Seaborn chart into a PNG buffer for PDF embedding."""
        sns.set_theme(style="whitegrid")
        fig, ax = plt.subplots(figsize=(7.2, 2.8), dpi=140)
        fig.patch.set_facecolor("#FFFFFF")

        if report_type in ("revenue", "payments", "monthly", "weekly", "daily"):
            labels = analytics_data["daily_revenue"]["labels"] or ["Today"]
            vals = analytics_data["daily_revenue"]["values"] or [0.0]
            ax.bar(labels, vals, color="#0D9488", width=0.55)
            ax.set_title("Daily Revenue Trend (INR)", fontsize=10, fontweight="bold", color="#0F2447")
            ax.set_ylabel("Revenue (INR)")
            ax.tick_params(axis="x", rotation=25, labelsize=8)
        elif report_type in ("occupancy", "utilization"):
            slots = analytics_data["top_slots"]
            if slots:
                labels = [s["slot_number"] for s in slots]
                vals = [s["uses"] for s in slots]
                sns.barplot(x=labels, y=vals, ax=ax, color="#1D4ED8")
                ax.set_title("Most Frequently Used Parking Slots", fontsize=10, fontweight="bold", color="#0F2447")
                ax.set_ylabel("Sessions")
            else:
                ax.text(0.5, 0.5, "No utilization data", ha="center", va="center")
        else:
            cats = analytics_data["category_distribution"] or {"No Data": 0}
            ax.bar(
                [k.replace("_", " ") for k in cats.keys()],
                list(cats.values()),
                color="#2563EB",
                width=0.5,
            )
            ax.set_title("Vehicle Category Distribution", fontsize=10, fontweight="bold", color="#0F2447")
            ax.set_ylabel("Vehicles")
            ax.tick_params(axis="x", labelsize=8)

        plt.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        buf.seek(0)
        return buf

    def generate_report(
        self,
        report_type: str,
        file_format: str = "csv",
        start_date: str = "",
        end_date: str = "",
        actor: str = "ADMIN",
    ) -> Path:
        """Build dataset + summary and export to CSV or PDF."""
        r_type = (report_type or "daily").lower()
        if r_type not in self.REPORT_TYPES:
            raise ValueError(f"Unsupported report type: {report_type}")
        fmt = (file_format or "csv").lower()
        if fmt not in ("csv", "pdf"):
            raise ValueError("Report format must be 'csv' or 'pdf'.")

        s_dt, e_dt = self._resolve_date_range(r_type, start_date, end_date)
        title = self.REPORT_TYPES[r_type]

        records = ParkingRecord.query.filter(
            ParkingRecord.entry_time >= s_dt, ParkingRecord.entry_time < e_dt
        ).order_by(ParkingRecord.entry_time.desc()).all()
        payments = Payment.query.filter(
            Payment.payment_date >= s_dt, Payment.payment_date < e_dt
        ).order_by(Payment.payment_date.desc()).all()
        reservations = Reservation.query.filter(
            Reservation.reservation_date >= s_dt.date(),
            Reservation.reservation_date < e_dt.date(),
        ).order_by(Reservation.created_at.desc()).all()
        slots = ParkingSlot.query.order_by(ParkingSlot.slot_number).all()

        analytics_data = self._analytics.get_full_analytics(
            s_dt.strftime("%Y-%m-%d"), (e_dt - timedelta(days=1)).strftime("%Y-%m-%d")
        )
        summary = {
            "Report Period": f"{s_dt.strftime('%Y-%m-%d')} to {(e_dt - timedelta(days=1)).strftime('%Y-%m-%d')}",
            "Total Vehicles Parked": str(analytics_data["summary"]["total_vehicles_parked"]),
            "Average Duration (min)": str(analytics_data["summary"]["avg_duration_minutes"]),
            "Peak Parking Hour": str(analytics_data["summary"]["peak_parking_hour"]),
            "Current Occupancy": f"{analytics_data['summary']['occupancy_percentage']}%",
            "Slot Utilization": f"{analytics_data['summary']['slot_utilization_percentage']}%",
            "Total Revenue": f"INR {analytics_data['summary']['total_revenue']:.2f}",
        }

        if r_type in ("payments", "revenue"):
            df = self._preprocessor.payments_dataframe(payments)
            if not df.empty:
                df = df[
                    [
                        "payment_reference",
                        "vehicle_registration",
                        "ticket_id",
                        "slot_number",
                        "total_amount",
                        "payment_method",
                        "payment_status",
                        "payment_day",
                    ]
                ]
        elif r_type == "reservations":
            df = self._preprocessor.reservations_dataframe(reservations)
        elif r_type in ("occupancy", "utilization"):
            df = self._preprocessor.slots_dataframe(slots)
            if not df.empty:
                rec_df = self._preprocessor.parking_records_dataframe(records)
                usage_map = rec_df["slot_number"].value_counts().to_dict() if not rec_df.empty else {}
                df["historical_sessions"] = df["slot_number"].map(lambda s: int(usage_map.get(s, 0)))
        else:
            df = self._preprocessor.parking_records_dataframe(records)
            if not df.empty:
                df = df[
                    [
                        "ticket_id",
                        "registration_number",
                        "vehicle_type",
                        "slot_number",
                        "parking_floor",
                        "entry_date",
                        "duration_minutes",
                        "final_fee",
                        "record_status",
                    ]
                ]

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{r_type}_report_{timestamp}.{fmt}"
        output_path = self._reports_dir / filename

        if fmt == "csv":
            exporter: BaseReportExporter = CSVReportExporter()
        else:
            chart_buf = self._build_chart_image(r_type, analytics_data)
            exporter = PDFReportExporter(chart_buf)

        exporter.export(title=title, df=df, summary=summary, output_path=output_path)
        self.log_audit(
            action="GENERATE_REPORT",
            entity_type="Report",
            entity_id=filename,
            details=f"Generated {title} ({fmt.upper()})",
            username=actor,
        )
        return output_path
