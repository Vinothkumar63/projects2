from django.core.mail import send_mail
from django.conf import settings

def forward_email(job, subject, body):
    send_mail(
        subject=f"[Job Request] {job.code_word}",
        message=body,
        from_email=settings.EMAIL_HOST_USER,
        recipient_list=[job.receiver_email],
        fail_silently=False,
    )
