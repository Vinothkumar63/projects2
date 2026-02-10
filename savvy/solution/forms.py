from django import forms
from .models import Estimation

class EstimationForm(forms.ModelForm):
    class Meta:
        model = Estimation
        fields = ['client_name', 'address', 'builder_name', 'name', 'description', 'job_type', 
                  'status', 'client_due_date', 'estimation_start_date', 'quotation_sent_date', 'invoice_status']
        widgets = {
            'client_due_date': forms.DateInput(attrs={'type': 'date'}),
            'estimation_start_date': forms.DateInput(attrs={'type': 'date'}),
            'quotation_sent_date': forms.DateInput(attrs={'type': 'date'}),
        }

class UploadFileForm(forms.Form):
    file = forms.FileField(label="Select Excel File (.xlsx)")
