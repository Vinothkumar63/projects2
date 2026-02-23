from django.contrib import admin
from django import forms
from django.contrib.auth.models import User
from .models import Client, Job, JobPicker, JobAssignment, EmailLog, Estimation, EstimationLog, Estimator, HistoricalJob

# Customize Admin Branding
admin.site.site_header = "Savvy Admin"
admin.site.site_title = "Savvy Admin Portal"
admin.site.index_title = "Welcome to Savvy Portal"

@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'company', 'phone', 'is_active', 'created_at']
    search_fields = ['name', 'email', 'company']
    list_filter = ['is_active', 'created_at']

class JobAssignmentInline(admin.TabularInline):
    model = JobAssignment
    extra = 0
    readonly_fields = ('assigned_at', 'responded_at', 'started_at', 'completed_at')
    can_delete = False
    
    def has_add_permission(self, request, obj=None):
        return False

@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ['title', 'client', 'job_type', 'priority', 'status', 'email_received_at', 'created_at', 'completed_at']
    list_filter = ['job_type', 'status', 'priority', 'created_at']
    search_fields = ['title', 'description', 'email_subject']
    date_hierarchy = 'created_at'
    inlines = [JobAssignmentInline]
    
    fieldsets = (
        ('Job Details', {
            'fields': ('title', 'client', 'description', 'job_type', 'location', 'priority', 'status')
        }),
        ('Email Source', {
            'fields': ('email_subject', 'email_body', 'email_received_at'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'completed_at'),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ('created_at', 'updated_at')

@admin.register(JobPicker)
class JobPickerAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'phone', 'is_available', 'created_at']
    search_fields = ['name', 'email']
    list_filter = ['is_available']

@admin.register(JobAssignment)
class JobAssignmentAdmin(admin.ModelAdmin):
    list_display = ['job', 'picker', 'status', 'assigned_at', 'started_at', 'completed_at']
    list_filter = ['status', 'assigned_at']
    search_fields = ['job__title', 'picker__name']

@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display = ('from_email', 'subject', 'received_at', 'processed', 'job')
    list_filter = ('processed', 'received_at')
    search_fields = ('from_email', 'subject', 'body', 'error_message')
    readonly_fields = ('from_email', 'subject', 'body', 'received_at', 'error_message')

@admin.register(Estimator)
class EstimatorAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'max_limit', 'is_active', 'connected_user')
    search_fields = ('name', 'email', 'user__username')
    list_filter = ('is_active',)

    def connected_user(self, obj):
        return obj.user.username if obj.user else "-"
    connected_user.short_description = 'Username'

    def get_form(self, request, obj=None, **kwargs):
        # Define the custom form dynamically or use a class-based definition
        # Using a class-based definition inside or outside is fine. 
        # Let's define the class implicitly here or use a helper.
        # But for diff clarity, let's define the class properly at module level or inline.
        # Actually, let's just create the Form class before the Admin class in the next step, 
        # or I can put it right here in the replacement.
        return EstimatorForm

class EstimatorForm(forms.ModelForm):
    username = forms.CharField(max_length=150, required=False, help_text="Required for login access")
    password = forms.CharField(widget=forms.PasswordInput, required=False, help_text="Leave empty to keep current password")
    trades = forms.MultipleChoiceField(choices=Job.JOB_TYPE_CHOICES, widget=forms.CheckboxSelectMultiple, required=False)
    
    class Meta:
        model = Estimator
        fields = '__all__'
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.user:
            self.fields['username'].initial = self.instance.user.username
            
    def clean_username(self):
        username = self.cleaned_data.get('username')
        # Check uniqueness, excluding current user's ID
        current_user_id = self.instance.user.pk if (self.instance.pk and self.instance.user) else None
        if username and User.objects.filter(username=username).exclude(pk=current_user_id).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def save(self, commit=True):
        estimator = super().save(commit=False)
        username = self.cleaned_data.get('username')
        password = self.cleaned_data.get('password')

        if username:
            if not estimator.user:
                # Create new user
                user = User.objects.create_user(username=username, email=estimator.email)
                if password:
                    user.set_password(password)
                user.save()
                estimator.user = user
            else:
                # Update existing user
                user = estimator.user
                user.username = username
                user.email = estimator.email
                if password:
                    user.set_password(password)
                user.save()
        
        if commit:
            estimator.save()
        return estimator

class EstimationLogInline(admin.TabularInline):
    model = EstimationLog
    extra = 0
    readonly_fields = ('timestamp', 'previous_values', 'new_values', 'changed_by')
    can_delete = False
    
    def has_add_permission(self, request, obj=None):
        return False

@admin.register(Estimation)
class EstimationAdmin(admin.ModelAdmin):
    list_display = ('client_id', 'client_name', 'job_type', 'job_sent_date',
                    'builder_name', 'status','yde_savvy_invoice_display', 'yde_solution_invoice_display',
                    'client_due_date', 'estimation_start_date', 'estimation_completion_date', 'created_at'
                    )
    list_filter = ('job_type', 'status',  'created_at') #'invoice_status',
    search_fields = ('client_id', 'client_name', 'address', 'builder_name', 'name')
    readonly_fields = ('created_at', 'updated_at')
    date_hierarchy = 'created_at'
    inlines = [EstimationLogInline]
    
    fieldsets = (
        ('Client Identifier', {
            'fields': ('client_id', 'client_name', 'builder_name', 'address')
        }),
        ('Job Details', {
            'fields': ('name', 'job_type', 'description', 'status', 'invoice_status')
        }),
        ('Assignment', {
            'fields': ('assigned_to',)
        }),
        ('Dates', {
            'fields': ('due_date', 'client_due_date', 'estimation_start_date', 'quotation_sent_date', 'approval_date')
        }),
        ('System Info', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.exclude(name='Bulk Import')

@admin.register(EstimationLog)
class EstimationLogAdmin(admin.ModelAdmin):
    list_display = ('estimation', 'timestamp', 'changed_by')
    readonly_fields = ('estimation', 'timestamp', 'previous_values', 'new_values', 'changed_by')
    
    def has_add_permission(self, request):
        return False

from .models import ClientCode
@admin.register(ClientCode)
class ClientCodeAdmin(admin.ModelAdmin):
    list_display = ('client_id', 'client_name', 'job_type', 'address')
    list_filter = ('job_type',)
    search_fields = ('client_id', 'client_name', 'address')
    
    def has_add_permission(self, request):
        return False
@admin.register(HistoricalJob)
class HistoricalJobAdmin(admin.ModelAdmin):
    list_display = ('client_name', 'job_number', 'job_type', 'date_completed', 'created_at')
    list_filter = ('job_type', 'date_completed')
    search_fields = ('client_name', 'job_number', 'address', 'description')
    readonly_fields = ('created_at',)
