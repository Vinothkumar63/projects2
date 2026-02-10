from django.core.management.base import BaseCommand
from solution.services.email_processor import EmailProcessor

class Command(BaseCommand):
    help = 'Process incoming emails and create jobs'
    
    def handle(self, *args, **options):
        # We wrap this in a try-except to handle potential connection errors gracefully
        try:
            processor = EmailProcessor()
            processor.process_emails()
            self.stdout.write(
                self.style.SUCCESS('Successfully processed emails')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error processing emails: {e}')
            )
