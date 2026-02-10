from django.core.management.base import BaseCommand
from solution.services.imap_client import fetch_unread_emails
from solution.services.email_parser import extract_subject, extract_body
from solution.services.keyword_detector import detect_job
from solution.services.email_forwarder import forward_email

class Command(BaseCommand):
    help = "Check email inbox and forward based on keywords"

    def handle(self, *args, **kwargs):
        emails = fetch_unread_emails()

        for msg in emails:
            subject = extract_subject(msg)
            body = extract_body(msg)

            job = detect_job(body)
            if job:
                forward_email(job, subject, body)
                self.stdout.write(
                    self.style.SUCCESS(f"Forwarded to {job.receiver_email}")
                )
            else:
                self.stdout.write(
                    self.style.WARNING("No matching keyword found")
                )
