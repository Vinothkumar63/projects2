from django import forms
from .models import Estimation

class EstimationForm(forms.ModelForm):
    class Meta:
        model = Estimation
        fields = ['client_name', 'address', 'builder_name', 'name', 'description', 'job_type', 
                  'status', 'client_due_date', 'job_sent_date'
                , 'estimation_start_date', 'estimation_completion_date', 
                  'yde_savvy_invoice_status','yde_savvy_invoice_date','yde_solution_invoice_status','yde_solution_invoice_date',]
        widgets = {
            'client_due_date': forms.DateInput(attrs={'type': 'date'}),
            'job_sent_date': forms.DateInput(attrs={'type': 'date'}),
            'estimation_start_date': forms.DateInput(attrs={'type': 'date'}),
            'estimation_completion_date': forms.DateInput(attrs={'type': 'date'}),
            'yde_savvy_invoice_date': forms.DateInput(attrs={'type': 'date'}),
            'yde_solution_invoice_date': forms.DateInput(attrs={'type': 'date'}),
           # 'invoice_date': forms.DateInput(attrs={'type': 'date'}),
        }
        
    def __init__(self, *args, **kwargs):
        super(EstimationForm, self).__init__(*args, **kwargs)
        self.fields['address'].required = True

class UploadFileForm(forms.Form):
    file = forms.FileField(label="Select Excel File (.xlsx)")
