import os
import datetime
import openpyxl
from django.core.management.base import BaseCommand
from solution.models import Estimation
from django.conf import settings

from django.utils import timezone

class Command(BaseCommand):
    help = 'Export Estimations (weekly or monthly) to an Excel file'

    def add_arguments(self, parser):
        parser.add_argument(
            '--period',
            type=str,
            default='all',
            help='Filter records by period: weekly (7 days), monthly (30 days), or all'
        )

    def handle(self, *args, **options):
        period = options['period'].lower()
        now = timezone.now()
        
        # Define backup path
        backup_dir = os.path.join(os.path.dirname(settings.BASE_DIR), 'backups')
        
        if not os.path.exists(backup_dir):
            os.makedirs(backup_dir)

        # Query data and set filename prefix
        estimations = Estimation.objects.all().order_by('-created_at')
        prefix = "backup_estimations"

        if period == 'weekly':
            seven_days_ago = now - datetime.timedelta(days=7)
            estimations = estimations.filter(created_at__gte=seven_days_ago)
            prefix = "weekly_backup"
        elif period == 'monthly':
            thirty_days_ago = now - datetime.timedelta(days=30)
            estimations = estimations.filter(created_at__gte=thirty_days_ago)
            prefix = "monthly_backup"

        # Generate filename with timestamp
        timestamp = now.strftime('%Y%m%d_%H%M')
        filename = f"{prefix}_{timestamp}.xlsx"
        filepath = os.path.join(backup_dir, filename)

        # Create workbook and sheet
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = f"{period.capitalize()} Backup"

        # Headers
        headers = [
            "Client ID", "Client Name", "Builder Name", "Assigned To (name)", 
            "Estimator", "Job Type", "Address", "Status", "Invoice Status",
            "Client Due Date", "Start Date", "Completion Date", "Quote Sent Date", 
            "Invoice Date", "Created At", "Description"
        ]
        ws.append(headers)

        # Style headers
        for cell in ws[1]:
            cell.font = openpyxl.styles.Font(bold=True)
            cell.fill = openpyxl.styles.PatternFill(start_color="DDDDDD", end_color="DDDDDD", fill_type="solid")

        for est in estimations:
            row = [
                est.client_id,
                est.client_name,
                est.builder_name,
                est.name,
                est.assigned_to.name if est.assigned_to else "Unassigned",
                est.get_job_type_display(),
                est.address,
                est.get_status_display(),
                est.get_invoice_status_display(),
                est.client_due_date.strftime('%Y-%m-%d') if est.client_due_date else "",
                est.estimation_start_date.strftime('%Y-%m-%d') if est.estimation_start_date else "",
                est.estimation_completion_date.strftime('%Y-%m-%d') if est.estimation_completion_date else "",
                est.quotation_sent_date.strftime('%Y-%m-%d') if est.quotation_sent_date else "",
                est.invoice_date.strftime('%Y-%m-%d') if est.invoice_date else "",
                est.created_at.strftime('%Y-%m-%d %H:%M') if est.created_at else "",
                est.description
            ]
            ws.append(row)

        # Auto-adjust column widths
        if estimations.exists():
            for column_cells in ws.columns:
                length = max(len(str(cell.value)) for cell in column_cells)
                ws.column_dimensions[column_cells[0].column_letter].width = length + 2

        # Save
        wb.save(filepath)
        self.stdout.write(self.style.SUCCESS(f"Successfully exported {estimations.count()} records ({period}) to {filepath}"))
