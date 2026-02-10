from django import template
from ..services.automation_service import AutomationService
from django.db.models import Count
from ..models import Estimation, Job

register = template.Library()

@register.simple_tag
def get_automation_status():
    return AutomationService.status()

@register.simple_tag
def get_admin_dashboard_stats():
    # Estimations by Job Type
    est_by_type = list(Estimation.objects.exclude(name='Bulk Import').values('job_type').annotate(count=Count('id')).order_by('-count'))
    # Estimations by Status
    est_by_status = list(Estimation.objects.exclude(name='Bulk Import').values('status').annotate(count=Count('id')).order_by('-count'))
    
    # Format for Chart.js
    labels_type = [item['job_type'] for item in est_by_type]
    data_type = [item['count'] for item in est_by_type]
    
    labels_status = [item['status'] for item in est_by_status]
    data_status = [item['count'] for item in est_by_status]

    return {
        'type_labels': labels_type,
        'type_data': data_type,
        'status_labels': labels_status,
        'status_data': data_status
    }
