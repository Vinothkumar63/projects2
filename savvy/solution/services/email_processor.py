import imaplib
import email
from email.header import decode_header
from django.conf import settings
from solution.models import Client, Job, EmailLog, Estimator, Estimation
from datetime import datetime
from django.utils import timezone
import re
from bs4 import BeautifulSoup

class EmailProcessor:
    def __init__(self):
        self.imap_server = settings.IMAP_HOST # Changed to IMAP_HOST based on settings.py
        self.email_account = settings.EMAIL_HOST_USER
        self.password = settings.EMAIL_HOST_PASSWORD
    
    def connect(self):
        """Connect to email server"""
        mail = imaplib.IMAP4_SSL(self.imap_server)
        mail.login(self.email_account, self.password)
        return mail
    
    def fetch_unread_emails(self):
        """Fetch all unread emails"""
        mail = self.connect()
        mail.select('inbox')
        
        # Search for unread emails
        status, messages = mail.search(None, 'UNSEEN')
        email_ids = messages[0].split()
        
        emails = []
        for email_id in email_ids:
            status, msg_data = mail.fetch(email_id, '(RFC822)')
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    emails.append(self.parse_email(msg))
        
        mail.close()
        mail.logout()
        return emails
    
    def parse_email(self, msg):
        """Parse email content"""
        # Get subject
        subject = decode_header(msg['subject'])[0][0]
        if isinstance(subject, bytes):
            subject = subject.decode()
        
        # Get from email
        from_email = msg.get('from')
        if '<' in from_email:
             from_email = re.findall(r'<([^>]+)>', from_email)[0]
        else:
             from_email = from_email.strip()

        
        # Get body (Text and HTML)
        body = ""
        html_body = ""
        
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                if content_type == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        body += payload.decode()
                elif content_type == "text/html":
                    payload = part.get_payload(decode=True)
                    if payload:
                        html_body += payload.decode()
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                content_type = msg.get_content_type()
                if content_type == "text/html":
                    html_body = payload.decode()
                    # Also try to get text version from HTML
                    soup = BeautifulSoup(html_body, 'html.parser')
                    body = soup.get_text(separator='\n')
                else:
                    body = payload.decode()
        
        return {
            'from_email': from_email,
            'subject': subject,
            'body': body or "",
            'html_body': html_body or "",
            'date': msg.get('date')
        }
    
    def extract_from_html(self, html_content, keywords):
        """
        Extract value from HTML table based on keywords.
        searches for a cell containing the keyword, and grabs the next cell's text.
        """
        if not html_content:
            return None, None
            
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Sort keywords by length
        sorted_keywords = sorted(keywords, key=len, reverse=True)
        
        for keyword in sorted_keywords:
            # Find element containing keyword (case-insensitive)
            # We look for td or th primarily
            target = soup.find(lambda tag: tag.name in ['td', 'th', 'b', 'strong'] and keyword.lower() in tag.get_text().lower())
            
            if target:
                # Scenario 1: Table Cell -> Next Cell
                if target.name in ['td', 'th']:
                    next_sibling = target.find_next_sibling(['td', 'th'])
                    if next_sibling:
                        return next_sibling.get_text().strip(), keyword
                
                # Scenario 2: Bold/Strong tag -> Text immediately following or in next sibling
                # This is harder to generalize, but often "<b>Client:</b> Name" or "<b>Client</b></td><td>Name</td>"
                # If the bold tag is inside a TD, we might have already matched the TD above, effectively.
                
                # Let's fallback to finding the parent TR and looking for the next cell if the direct sibling lookup failed
                parent_tr = target.find_parent('tr')
                if parent_tr:
                    cells = parent_tr.find_all(['td', 'th'])
                    # Find index of the cell containing our target
                    for i, cell in enumerate(cells):
                        if keyword.lower() in cell.get_text().lower():
                            if i + 1 < len(cells):
                                return cells[i+1].get_text().strip(), keyword
                                
        return None, None

    def extract_field(self, body, keywords):
        """
        Extract a value based on a list of potential prefixes/keywords.
        Returns the first match found.
        """
        # Sort keywords by length (descending) to match longest specific phrases first
        # e.g. "Builder Details" before "Builder"
        sorted_keywords = sorted(keywords, key=len, reverse=True)
        
        for keyword in sorted_keywords:
            # Escape keyword just in case it contains special regex chars
            escaped_keyword = re.escape(keyword)
            # Pattern:
            # (?:^|\n)      -> Start of string or new line
            # [ \t]*        -> Optional leading indentation (but NOT newlines)
            # Keyword       -> The keyword
            # [ \t]*[:\-=|]?[ \t]* -> Separator (colon, dash, equal, pipe) and spaces
            # (.*?)         -> The content (non-greedy) to capture
            # (?:\n|$)      -> End of line or string
            pattern = rf'(?:^|\n)[ \t]*{escaped_keyword}[ \t]*[:\-=|]?[ \t]*(.*?)(?:\n|$)'
            
            match = re.search(pattern, body, re.IGNORECASE)
            if match:
                value = match.group(1).strip()
                if value: # Ensure it's not empty
                    return value, keyword
        return None, None

    def process_emails(self):
        """Process all unread emails and create jobs/estimations"""
        emails = self.fetch_unread_emails()
        
        for email_data in emails:
            try:
                # Log the email
                email_log = EmailLog.objects.create(
                    from_email=email_data['from_email'],
                    subject=email_data['subject'],
                    body=email_data['body']
                )
                
                body = email_data['body']
                html_body = email_data['html_body']
                subject = email_data['subject']
                
                # Helper to try both Text and HTML extraction
                def extract(candidates):
                    # Try Text first
                    val, key = self.extract_field(body, candidates)
                    if val: return val, key
                    # Try HTML if text failed
                    val, key = self.extract_from_html(html_body, candidates)
                    if val: return val, key
                    return None, None
                
                # --- 1. Extract Details ---
                
                # Client Name extraction
                client_name_candidates = ['Client Name', 'Client', 'Name']
                client_name, _ = extract(client_name_candidates)
                
                if not client_name:
                    # Fallback to subject (User Request: "assign the subject for that")
                    # We accept the subject as the name even if it doesn't look like a "traditional" name,
                    # unless it is obviously an email address (contains @), in which case we might default or strip it.
                    # But request was specific: "if client name not defined in mail assign the subject"
                    clean_subject = subject.strip()
                    if clean_subject:
                         client_name = clean_subject
                    else:
                         client_name = "Unknown Client"
                
                # Builder extraction
                builder_candidates = ['Builder Name', 'Builder', 'Builder Details']
                builder_name, _ = extract(builder_candidates)
                if not builder_name:
                    builder_name = "Pending"
                
                # Address extraction
                address_candidates = ['Address', 'Location', 'Site', 'Site Address', 'Property Address']
                address, _ = extract(address_candidates)
                if not address:
                    address = "Update details in Dashboard"
                
                # Trade extraction
                trade_candidates = ['Trade', 'Trade Name', 'Job Type']
                extracted_trade, _ = extract(trade_candidates)
                
                # Estimator extraction
                estimator_candidates = ['Estimator', 'Estimator Name']
                estimator_name, _ = extract(estimator_candidates)
                
                
                # --- 2. Determine Job Type ---
                if extracted_trade:
                    # Try to map extracted trade string to our known types
                    est_type = self.map_trade_string(extracted_trade)
                else:
                    # Fallback to keyword search
                    est_type = self.classify_estimation_type(subject, body)


                # --- 3. Clean Description ---
                clean_body = body
                if estimator_name:
                    clean_body = f"Estimator: {estimator_name}\n\n{clean_body}"

                
                # --- 4. Database Operations ---
                
                # Get or create client
                client, created = Client.objects.get_or_create(
                    email=email_data['from_email'],
                    defaults={'name': client_name}
                )
                
                # If client existed but had a default/email name, update it? 
                # Or if we have a "better" name now from the subject/body
                if client.name == "Unknown Client" or '@' in client.name:
                     if client_name and client_name != "Unknown Client" and '@' not in client_name:
                        client.name = client_name
                        client.save()
                
                # Assign Estimator logic
                assigned_estimator_name = "Pending"
                assign_error = None
                
                assigned_est, assign_error = self.assign_estimator(est_type)
                
                if assigned_est:
                    assigned_estimator_name = assigned_est.name
                else:
                    assigned_estimator_name = "Unassigned"
                
                # Create Estimation
                estimation = Estimation.objects.create(
                    client_name=client_name,
                    client_id="", # Will be auto-generated
                    job_type=est_type,
                    address=address,
                    builder_name=builder_name,
                    name=assigned_estimator_name,
                    description=clean_body,
                    status='PENDING'
                )

                # Special logging for full capacity
                if assigned_estimator_name == "Unassigned" and assign_error == "All estimators full":
                    email_log.error_message = f"MAIL FULL DETECTED: Could not assign trade {est_type}. {assign_error}"
                    email_log.save() 

                
                # Log the creation
                from django.forms.models import model_to_dict
                from solution.models import EstimationLog
                
                fields_to_track = ['client_name', 'address', 'builder_name', 'name', 'description', 'job_type', 'status']
                initial_state = model_to_dict(estimation, fields=fields_to_track)
                
                EstimationLog.objects.create(
                    estimation=estimation,
                    previous_values={},
                    new_values=initial_state,
                    changed_by=None
                )

                # Mark processed
                email_log.processed = True
                email_log.save()
                
            except Exception as e:
                # If logs are not initialized because creation failed, just print
                if 'email_log' in locals():
                    email_log.error_message = str(e)
                    email_log.save()
                else:
                    print(f"Failed to process email: {e}")

    
    def map_trade_string(self, trade_str):
        """Map a raw string to a valid Job Type enum"""
        trade_str = trade_str.upper()
        if 'PAINT' in trade_str: return 'PAINTING'
        if 'TILE' in trade_str or 'TILING' in trade_str: return 'TILING'
        if 'RENDER' in trade_str: return 'RENDERING'
        if 'CLAD' in trade_str: return 'CLADDING'
        return 'PAINTING' # Default fallback if we can't map
    
    
    def assign_estimator(self, job_type):
        """
        Assign an estimator based on load balancing and limits.
        Returns (Estimator Object, error_message)
        """
        candidates = []
        all_estimators = Estimator.objects.filter(is_active=True)
        
        for est in all_estimators:
            # Flexible check: exact match or partial (case insensitive just in case)
            if any(job_type.upper() == t.upper() for t in est.trades):
                candidates.append(est)
        
        if not candidates:
            return None, "No estimators found for this trade"
            
        # Calculate Load
        candidate_loads = []
        for est in candidates:
            current_load = Estimation.objects.filter(
                name=est.name,
                status__in=['PENDING', 'IN_PROGRESS']
            ).count()
            candidate_loads.append((est, current_load))
            
        # Sort by Load (Minimising first)
        candidate_loads.sort(key=lambda x: x[1])
        
        # Pick first one under limit
        for est, load in candidate_loads:
            if load < est.max_limit:
                return est, None
                
        return None, "All estimators full"

    def classify_estimation_type(self, subject, body):
        """Classify job based on keywords in email content for Estimations"""
        text = (subject + " " + body).lower()
        
        JOB_KEYWORDS = {
            'PAINTING': ['painting', 'paint', 'painter', 'wall paint', 'color', 'brush', 'repaint'],
            'TILING': ['tiling', 'tile', 'tiler', 'grout', 'ceramic', 'bathroom tiles', 'kitchen tiles'],
            'RENDERING': ['rendering', 'render', 'plaster', 'stucco', 'plastering', 'cement render'],
            'CLADDING': ['cladding', 'clad', 'siding', 'facade', 'weatherboard', 'panel'],
        }
        
        match_scores = {}
        for job_type, keywords in JOB_KEYWORDS.items():
            score = sum(1 for keyword in keywords if keyword in text)
            match_scores[job_type] = score
        
        if max(match_scores.values()) > 0:
            return max(match_scores, key=match_scores.get)
        else:
            return 'PAINTING'  # Default job type
