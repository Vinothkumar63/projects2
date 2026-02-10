from solution.models import Job, JobPicker, JobAssignment
from django.db.models import Count
from django.conf import settings
from django.core.mail import EmailMessage

class JobRouter:
    def assign_job(self, job):
        """Assign job to picker with matching skills"""
        # Find available pickers with matching skills
        # We need to filter based on the JSON list. 
        # Django's JSONField lookups can be tricky depending on DB backend (SQLite has limited JSON support in older versions, but 6.0 should be fine).
        # A simple contains lookup might work if skills is a list of strings
        
        all_pickers = JobPicker.objects.filter(is_available=True)
        available_pickers = []
        for picker in all_pickers:
            if job.job_type in picker.skills:
                available_pickers.append(picker)
        
        if not available_pickers:
            # No available pickers, job stays in queue
            return None
        
        # Select first available picker (or random)
        selected_picker = available_pickers[0]
        
        # Create assignment
        assignment = JobAssignment.objects.create(
            job=job,
            picker=selected_picker,
            status='PENDING'
        )
        
        job.status = 'ASSIGNED'
        job.save()
        
        # Send notification to picker
        self.notify_picker(assignment)
        
        return assignment
    
    def notify_picker(self, assignment):
        """Forward original email to assigned job picker"""
        
        job = assignment.job
        picker = assignment.picker
        
        # Create email with original content forwarded
        email = EmailMessage(
            subject=f'[JOB ASSIGNED] {job.email_subject}',
            body=f'''
You have been assigned a new job from {job.client.name}

JOB DETAILS:
-----------
Type: {job.get_job_type_display()}
Client: {job.client.name} ({job.email_subject})
Priority: {job.priority}
Received: {job.email_received_at}

ORIGINAL EMAIL:
-----------
From: {job.client.email}
Subject: {job.email_subject}

{job.email_body}

-----------
Please contact the client directly to proceed.
            ''',
            from_email=settings.EMAIL_HOST_USER, # Use host user as sender
            to=[picker.email],  # Direct email, no user account needed
            reply_to=[job.client.email]  # Picker can reply directly to client
        )
        
        email.send(fail_silently=False)
