from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from .models import Estimation, EstimationLog
from .forms import EstimationForm
from django.forms.models import model_to_dict
import json
from .services.automation_service import AutomationService
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt

# Create your views here.

# Create your views here.

@staff_member_required
def toggle_automation(request):
    if request.method == "POST":
        action = request.POST.get('action')
        if action == "start":
            AutomationService.start()
            return JsonResponse({'status': 'active', 'message': 'Automation Started'})
        elif action == "stop":
            AutomationService.stop()
            return JsonResponse({'status': 'inactive', 'message': 'Automation Stopped'})
    
    # GET request returns status
    try:
        status = AutomationService.status()
        return JsonResponse({
            'status': 'active' if status['active'] else 'inactive', 
            'thread': status['thread_active']
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)})

@login_required
def estimator_dashboard(request):
    # Exclude "Bulk Import" records so they act as Reference Clients only,
    # not active estimations on the dashboard.
    estimations = Estimation.objects.exclude(name='Bulk Import').order_by('-created_at')
    return render(request, 'solution/dashboard.html', {'estimations': estimations})

def create_estimation(request):
    initial_data = {}
    if request.user.is_authenticated and hasattr(request.user, 'estimator'):
        initial_data['name'] = request.user.estimator.name
        if request.user.estimator.trades and len(request.user.estimator.trades) > 0:
            # Check if trade is valid choice? Assuming trades stored match choices keys ('PAINTING', etc.)
            # If trades are stored as "Painting" (label), we might need mapping.
            # Models say trades is list of strings. Assuming they match keys or we just try first.
            first_trade = request.user.estimator.trades[0]
            # Simple check if it matches keys, otherwise upper()
            initial_data['job_type'] = first_trade.upper()

    if request.method == 'POST':
        form = EstimationForm(request.POST)
        if form.is_valid():
            estimation = form.save(commit=False)
            if request.user.is_authenticated and hasattr(request.user, 'estimator'):
                estimation.assigned_to = request.user.estimator
            estimation.save()
            return redirect('estimator_dashboard')
    else:
        form = EstimationForm(initial=initial_data)
        
    return render(request, 'solution/estimation_form.html', {'form': form, 'title': 'Create Estimation'})

def client_search(request):
    q = request.GET.get('q', '').strip()

    if len(q) < 2:
        return JsonResponse([], safe=False)

    clients = (
        Estimation.objects
        .filter(client_name__icontains=q)
        .values_list('client_name', flat=True)
        .distinct()[:10]
    )

    return JsonResponse(list(clients), safe=False)    

def update_estimation(request, pk):
    estimation = get_object_or_404(Estimation, pk=pk)
    
    # Capture state before update
    # We serialize specific fields we care about tracking
    fields_to_track = ['client_name', 'address', 'builder_name', 'name', 'job_type', 'status']
    previous_state = model_to_dict(estimation, fields=fields_to_track)
    
    if request.method == 'POST':
        form = EstimationForm(request.POST, instance=estimation)
        if form.is_valid():
            # Save the new state
            new_estimation = form.save()
            
            # Capture state after update
            new_state = model_to_dict(new_estimation, fields=fields_to_track)
            
            # Check if anything changed
            changes_detected = False
            for field in fields_to_track:
                if previous_state.get(field) != new_state.get(field):
                    changes_detected = True
                    break
            
            if changes_detected:
                EstimationLog.objects.create(
                    estimation=new_estimation,
                    previous_values=previous_state,
                    new_values=new_state,
                    changed_by=request.user if request.user.is_authenticated else None
                )
            
            return redirect('estimator_dashboard')
    else:
        form = EstimationForm(instance=estimation)
    
    # Check if this is an AJAX request for Modal
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return render(request, 'solution/partials/estimation_form_modal_content.html', {'form': form})
    
    return render(request, 'solution/estimation_form.html', {'form': form, 'title': 'Update Estimation'})

def estimation_logs(request, pk):
    estimation = get_object_or_404(Estimation, pk=pk)
    logs = estimation.logs.all().order_by('-timestamp')
    return render(request, 'solution/estimation_logs.html', {'estimation': estimation, 'logs': logs})

def client_codes(request):
    # Get distinct client IDs to avoid duplicates
    # We aggregate by valid IDs that follow our pattern
    estimations = Estimation.objects.exclude(client_id="").order_by('client_name')
    
    unique_rows = {}
    
    for est in estimations:
        cid = est.client_id
        # Expected format: P-CEN26-0001
        parts = cid.split('-')
        
        # We need at least 3 parts: Trade, Middle(Code+Year), Seq
        if len(parts) >= 3:
            trade = parts[0]
            middle = parts[1] # CEN26
            
            # Key for uniqueness: Client Name + Trade + Middle
            key = (est.client_name, cid.rsplit('-', 1)[0]) # Key is "ClientName_P-CEN26"
            
            if key not in unique_rows:
                # Parse Middle: Prefix is all but last 2 digits, Year is last 2 digits
                if len(middle) > 2:
                    cust_code = middle[:-2]
                    year = middle[-2:]
                else:
                    cust_code = middle
                    year = ""
                
                file_prefix = f"{trade}-{middle}-"
                
                unique_rows[key] = {
                    'client_name': est.client_name,
                    'trade': trade,
                    'cust_code': cust_code,
                    'year': year,
                    'file_prefix': file_prefix
                }
    
    context = {'rows': list(unique_rows.values())}
    return render(request, 'solution/client_codes.html', context)

from .forms import UploadFileForm
import openpyxl

from django.contrib import messages

def import_clients(request):
    if request.method == 'POST':
        form = UploadFileForm(request.POST, request.FILES)
        if form.is_valid():
            excel_file = request.FILES['file']
            
            if not excel_file.name.endswith(('.xlsx', '.xls')):
                messages.error(request, "Invalid file format. Please upload an Excel file (.xlsx, .xls).")
                return redirect('client_codes')
                
            try:
                wb = openpyxl.load_workbook(excel_file)
                ws = wb.active
                
                rows = list(ws.iter_rows(values_only=True))
                if not rows or len(rows) < 2:
                    messages.warning(request, "File appears to be empty or missing data.")
                    return redirect('client_codes')

                # Header detection logic
                header_row = [str(cell).strip().lower() for cell in rows[0] if cell]
                
                # Default indices (fallback)
                name_idx, addr_idx, job_idx, id_idx, prefix_idx = 0, 1, 2, -1, -1
                
                # Smart detection
                # Convert headers to lower case for comparison
                header_row_lower = [str(cell).strip().lower() for cell in rows[0] if cell]
                
                # We need to map based on the original header row index
                # header_row (original) might have empty cells, so we should enumerate the ORIGINAL row
                
                for idx, cell in enumerate(rows[0]):
                    if not cell: continue
                    h = str(cell).strip().lower()
                    
                    if 'job prefix' in h: prefix_idx = idx
                    elif 'digit 1' in h: job_idx = idx
                    elif 'client name' in h: name_idx = idx
                    elif 'address' in h: addr_idx = idx
                    elif 'client id' in h or ('code' in h and 'cust' not in h): id_idx = idx
                    
                    # Fallback matches if specific ones not found yet
                    elif name_idx == -1 and ('name' in h and 'client' in h): name_idx = idx
                    elif job_idx == -1 and ('job' in h or 'type' in h): job_idx = idx
                
                # If still defaults
                if name_idx == -1 and addr_idx == -1 and job_idx == -1:
                    name_idx, addr_idx, job_idx = 0, 1, 2

                count = 0
                error_count = 0
                created_count = 0
                
                # Iterate data rows
                for row in rows[1:]:
                    try:
                        if not row: continue

                        def get_val(idx):
                            if idx >= 0 and idx < len(row) and row[idx]:
                                return str(row[idx]).strip()
                            return ""

                        client_name = get_val(name_idx)
                        # Fallback for name if using default indices
                        if not client_name and name_idx == -1 and len(row) > 0: 
                            client_name = str(row[0]).strip()
                        
                        if not client_name: continue # Required field
                        
                        client_id = get_val(id_idx)
                        # Prefix Logic: P-1ST26- -> P-1ST26-0001
                        job_prefix = get_val(prefix_idx)
                        
                        if not client_id and job_prefix:
                            if job_prefix.endswith('-'):
                                client_id = f"{job_prefix}0000"
                            else:
                                client_id = f"{job_prefix}-0000"

                        address = get_val(addr_idx) or "Imported Address"
                        
                        job_type_raw = get_val(job_idx).upper()
                        # Fallback for job type
                        if not job_type_raw and job_idx == -1 and len(row) > 2:
                            job_type_raw = str(row[2]).strip().upper()
                        
                        # Infer from Prefix if still empty
                        if not job_type_raw and job_prefix:
                            if job_prefix.upper().startswith('P'): job_type_raw = 'P'
                            elif job_prefix.upper().startswith('T'): job_type_raw = 'T'
                            elif job_prefix.upper().startswith('R'): job_type_raw = 'R'
                            elif job_prefix.upper().startswith('C'): job_type_raw = 'C'

                        # Normalize Job Type (Handle P/T/R/C from "Digit 1" or full words)
                        job_type = 'PAINTING'
                        if job_type_raw:
                            if job_type_raw == 'P' or 'PAINT' in job_type_raw: job_type = 'PAINTING'
                            elif job_type_raw == 'T' or 'TILE' in job_type_raw: job_type = 'TILING'
                            elif job_type_raw == 'R' or 'RENDER' in job_type_raw: job_type = 'RENDERING'
                            elif job_type_raw == 'C' or 'CLAD' in job_type_raw: job_type = 'CLADDING'
                        
                        # Create Estimation
                        Estimation.objects.create(
                            client_id=client_id, # Can be empty, model will handle generation if empty
                            client_name=client_name,
                            address=address,
                            job_type=job_type,
                            name="Bulk Import",
                            description=f"Imported from {excel_file.name}",
                            status='PENDING'
                        )
                        created_count += 1
                        count += 1
                    except Exception as row_error:
                        print(f"Row Error: {row_error}")
                        error_count += 1
                        continue

                if created_count > 0:
                    messages.success(request, f"Successfully imported {created_count} clients.")
                elif error_count > 0:
                    messages.warning(request, f"Import finished but {error_count} rows failed. No clients added.")
                else:
                    messages.info(request, "No data found in the file to import.")
                    
                return redirect('client_codes')
            except Exception as e:
                print(f"Import Error: {e}")
                messages.error(request, f"Critical Import Error: {str(e)}")
                return redirect('client_codes')
    
    return redirect('client_codes')
