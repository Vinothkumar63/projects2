from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.html import format_html
from django.core.exceptions import ValidationError
import re

class Client(models.Model):
    name = models.CharField(max_length=200)
    email = models.EmailField(unique=True)
    company = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    
    def __str__(self):
        return f"{self.name} ({self.email})"

class JobPicker(models.Model):
    name = models.CharField(max_length=200)
    email = models.EmailField(unique=True )  # Direct email, no login needed
    phone = models.CharField(max_length=20, blank=True)
    skills = models.JSONField(default=list)  # Store job types they handle
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    
    def __str__(self):
        return f"{self.name} ({self.email})"

class Estimator(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    max_limit = models.IntegerField(default=5, help_text="Maximum jobs to assign per day")
    is_active = models.BooleanField(default=True)
    trades = models.JSONField(default=list, help_text="List of job types (e.g. ['PAINTING', 'TILING'])")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Job(models.Model):
    JOB_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ASSIGNED', 'Assigned'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    ]
    
    PRIORITY_CHOICES = [
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
        ('URGENT', 'Urgent'),
    ]
    
    JOB_TYPE_CHOICES = [
        ('PAINTING', 'Painting'),
        ('TILING', 'Tiling'),
        ('RENDERING', 'Rendering'),
        ('CLADDING', 'Cladding'),
        ('OTHERS', 'Others'),
    ]

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='jobs')
    title = models.CharField(max_length=200)
    description = models.TextField()
    job_type = models.CharField(max_length=50, choices=JOB_TYPE_CHOICES, default='OTHERS')
    location = models.CharField(max_length=255, blank=True)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='MEDIUM')
    
    status = models.CharField(max_length=20, choices=JOB_STATUS_CHOICES, default='PENDING')
    
    email_subject = models.CharField(max_length=255, blank=True)
    email_body = models.TextField(blank=True)
    email_received_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"{self.title} ({self.get_status_display()})"

class JobAssignment(models.Model):
    ASSIGNMENT_STATUS = [
        ('PENDING', 'Pending Acceptance'),
        ('ACCEPTED', 'Accepted'),
        ('REJECTED', 'Rejected'),
        ('COMPLETED', 'Completed'),
    ]
    
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='assignments')
    picker = models.ForeignKey(JobPicker, on_delete=models.CASCADE, related_name='assignments')
    status = models.CharField(max_length=20, choices=ASSIGNMENT_STATUS, default='PENDING')
    
    assigned_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    notes = models.TextField(blank=True)
    
    def __str__(self):
        return f"{self.job.title} -> {self.picker.name}"

class EmailLog(models.Model):
    from_email = models.CharField(max_length=255)
    subject = models.CharField(max_length=255)
    body = models.TextField()
    received_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False)
    error_message = models.TextField(blank=True, null=True)
    job = models.ForeignKey(Job, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"Email from {self.from_email} at {self.received_at}"

class Estimation(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('ON_HOLD', 'On Hold'),
        ('CANCELLED', 'Cancelled'),
    ]

    JOB_TYPE_CHOICES = [
        ('PAINTING', 'Painting'),
        ('TILING', 'Tiling'),
        ('RENDERING', 'Rendering'),
        ('CLADDING', 'Cladding'),
        ('OTHERS', 'Others'),
    ]

    INVOICE_STATUS_CHOICES = [
        ('NOT_SENT', 'Not Sent'),
        ('SENT', 'Sent'),
        ('PAID', 'Paid'),
        ('OVERDUE', 'Overdue'),
    ]
    
    name = models.CharField(max_length=255, default="New Estimation")
    client_name = models.CharField(max_length=255)
    client_id = models.CharField(
        max_length=50, 
        blank=True, 
        default=""
    )
    job_type = models.CharField(max_length=50, choices=JOB_TYPE_CHOICES, default='OTHERS')
    address = models.TextField(blank=True)
    description = models.TextField(blank=True)
    builder_name = models.CharField(max_length=255, blank=True)
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    #invoice_status = models.CharField(max_length=20, choices=INVOICE_STATUS_CHOICES, default='NOT_SENT')
    
    due_date = models.DateField(null=True, blank=True)
    client_due_date = models.DateField(null=True, blank=True, verbose_name="Client Due Date")
    job_sent_date = models.DateField(null=True, blank=True, verbose_name="Job Sent Date")
    
    assigned_to = models.ForeignKey(Estimator, on_delete=models.SET_NULL, null=True, blank=True, related_name='estimations')
    
    estimation_start_date = models.DateField(null=True, blank=True)
    estimation_completion_date = models.DateField(null=True, blank=True)
    # Yde Savvy Invoice
    yde_savvy_invoice_status = models.CharField(
    max_length=20,
    choices=INVOICE_STATUS_CHOICES,
    default='NOT_SENT'
    )

    yde_savvy_invoice_date = models.DateField(null=True, blank=True)


# Yde Solution Invoice
    yde_solution_invoice_status = models.CharField(
        max_length=20,
        choices=INVOICE_STATUS_CHOICES,
        default='NOT_SENT'
    )

    yde_solution_invoice_date = models.DateField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    def yde_solution_invoice_display(self):
        if self.yde_solution_invoice_status == "SENT" and self.yde_solution_invoice_date:
            return f"Sent - {self.yde_solution_invoice_date.strftime('%b %d, %Y')}"
        return "Not Sent"
    def yde_savvy_invoice_display(self):
        if self.yde_savvy_invoice_status == "SENT" and self.yde_savvy_invoice_date:
            return f"Sent - {self.yde_savvy_invoice_date.strftime('%b %d, %Y')}"
        return "Not Sent"
    
    def save(self, *args, **kwargs):
        # Ensure fields are stripped for consistent comparison
        self.client_name = self.client_name.strip()
        self.address = self.address.strip()
        
        # Determine if ID regeneration is required
        regenerate_id = False
        
        if not self.client_id:
            regenerate_id = True
        elif self.pk:
            try:
                # Compare critical fields against DB to detect changes
                old_instance = Estimation.objects.get(pk=self.pk)
                # Use strict comparison to catch any change
                if (old_instance.client_name != self.client_name or 
                    old_instance.address != self.address or 
                    old_instance.job_type != self.job_type):
                    regenerate_id = True
            except Estimation.DoesNotExist:
                # Should not happen for existing PK, but handle safely
                regenerate_id = True

        # Generate ID ONLY when address exists and needs generation
        if regenerate_id and self.address:
            # Clear current ID to allow regeneration/reuse logic to function
            self.client_id = ""
            
            # Reuse ID if same client + address + job_type (strict match)
            # AND address is NOT the placeholder 'Update details in Dashboard'
            is_placeholder = self.address.lower() == "update details in dashboard"
            
            existing = None
            if not is_placeholder:
                # Using iexact for client/address to match user intent of "same"
                existing = Estimation.objects.filter(
                    client_name__iexact=self.client_name,
                    address__iexact=self.address,
                    job_type=self.job_type 
                ).exclude(pk=self.pk).first()

            if existing:
                self.client_id = existing.client_id
            else:
                # Trade prefix from map (UNCHANGED)
                prefix_map = {
                    'PAINTING': 'P',
                    'TILING': 'T',
                    'RENDERING': 'R',
                    'CLADDING': 'C'
                }
                trade_prefix = prefix_map.get(self.job_type, 'E')
                
                # Generate unique client prefix
                clean_name = re.sub(r'[^A-Za-z0-9]', '', self.client_name.upper())
                
                # PREFIX LOGIC:
                # 1. Try standard 3-char prefix
                # 2. Try Initials-based prefix
                # 3. Try Numeric suffix (seven/some possibilities fallback)
                candidates = [clean_name[:3]]
                
                # Initials attempt
                words = re.findall(r'[A-Za-z]+', self.client_name.upper())
                if words:
                    alt = ''.join(w[0] for w in words)
                    candidates.append((alt + clean_name)[:3])
                
                # Numeric fallbacks (CE1..CE9)
                for i in range(1, 10):
                    candidates.append(f"{clean_name[:2]}{i}")

                client_prefix = candidates[0] # Default fallback

                for candidate in candidates:
                    if not candidate: continue
                    
                    # Check if this prefix is taken by a DIFFERENT client
                    # We accept if it is taken by US (Same Client Name)
                    is_taken = Estimation.objects.filter(
                        client_id__contains=f"-{candidate}"
                    ).exclude(client_name__iexact=self.client_name).exists()
                    
                    if not is_taken:
                        client_prefix = candidate
                        break

                # Year (YY)
                year = timezone.now().strftime('%y')

                # Sequence logic: Find MAX sequence across ALL trades for this client
                # This ensures P-CEN...0001 is followed by T-CEN...0002
                
                existing_ids = Estimation.objects.filter(
                    client_id__contains=f"-{client_prefix}{year}-"
                ).exclude(name='Bulk Import').values_list('client_id', flat=True)

                max_seq = 0
                for eid in existing_ids:
                    try:
                        # Format: T-CEN26-0001. Split on '-'. Last part is seq.
                        parts = eid.split('-')
                        if len(parts) >= 3:
                            seq = int(parts[-1])
                            if seq > max_seq:
                                max_seq = seq
                    except (ValueError, IndexError):
                        continue
                
                # Fallback: Count ALL estimations for this client (including legacy/imported "104")
                # This ensures if we have "104" (1 record), the next one is 2.
                total_existing = Estimation.objects.filter(
                    client_name__iexact=self.client_name
                ).exclude(name='Bulk Import').count()
                
                # New Sequence is Max of (Formatted Sequence, Total Count) + 1
                new_num = max(max_seq, total_existing) + 1

                # Final ID
                self.client_id = f"{trade_prefix}-{client_prefix}{year}-{new_num:04d}"

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.client_name} - {self.name}"

class ClientCodeManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(name='Bulk Import')

class ClientCode(Estimation):
    objects = ClientCodeManager()
    
    class Meta:
        proxy = True
        verbose_name = 'Client Code'
        verbose_name_plural = 'Client Codes'

class HistoricalJob(models.Model):
    JOB_TYPE_CHOICES = [
        ('PAINTING', 'Painting'),
        ('TILING', 'Tiling'),
        ('RENDERING', 'Rendering'),
        ('CLADDING', 'Cladding'),
        ('OTHERS', 'Others'),
    ]

    client_name = models.CharField(max_length=255)
    address = models.TextField(blank=True)
    job_type = models.CharField(max_length=50, choices=JOB_TYPE_CHOICES, default='OTHERS')
    job_number = models.CharField(max_length=100, blank=True, verbose_name="Old Job Number")
    date_completed = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True)
    import_source = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.client_name} - {self.job_number or 'No Number'}"

class EstimationLog(models.Model):
    estimation = models.ForeignKey(Estimation, on_delete=models.CASCADE, related_name='logs')
    timestamp = models.DateTimeField(auto_now_add=True)
    previous_values = models.JSONField(default=dict)
    new_values = models.JSONField(default=dict)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    def __str__(self):
        return f"Log for {self.estimation.client_name} at {self.timestamp}"

class AutomationControl(models.Model):
    is_active = models.BooleanField(default=False)
    last_updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name_plural = "Automation Control"

    def __str__(self):
        return f"Automation is {'ON' if self.is_active else 'OFF'}"
