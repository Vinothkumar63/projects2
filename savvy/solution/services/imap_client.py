import imaplib
import email
from django.conf import settings

def fetch_unread_emails():
    # DEBUG first (outside login)
    print("DEBUG USER =", settings.EMAIL_HOST_USER)
    print("DEBUG PASS =", settings.EMAIL_HOST_PASSWORD)

    # Connect to Gmail IMAP
    mail = imaplib.IMAP4_SSL(settings.IMAP_HOST)

    # Login (ONLY credentials here)
    mail.login(
        settings.EMAIL_HOST_USER,
        settings.EMAIL_HOST_PASSWORD
    )

    mail.select("inbox")

    status, messages = mail.search(None, "UNSEEN")
    email_ids = messages[0].split()

    emails = []
    for e_id in email_ids:
        _, msg_data = mail.fetch(e_id, "(RFC822)")
        for response in msg_data:
            if isinstance(response, tuple):
                msg = email.message_from_bytes(response[1])
                emails.append(msg)

    mail.logout()
    return emails

