from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from .forms import EstimationForm
from django.forms.models import model_to_dict
import json
from .services.automation_service import AutomationService
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Q
import datetime
import openpyxl
from .models import Estimation, EstimationLog, HistoricalJob, Estimator

# Create your views here.

# Create your views here.

def parse_date(date_val):
    if not date_val:
        return None
    if isinstance(date_val, datetime.datetime):
        return date_val.date()
    if isinstance(date_val, datetime.date):
        return date_val
    if isinstance(date_val, str):
        # Try common formats
        for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y', '%d-%m-%Y', '%Y/%m/%d'):
            try:
                return datetime.datetime.strptime(date_val.strip(), fmt).date()
            except ValueError:
                continue
    return None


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

    # Get distinct (client_name, job_type) pairs matching the query
    # We want to show the user all variations so they can pick the right one
    qs = Estimation.objects.filter(client_name__icontains=q)
    # Filter by Estimator's Trades if applicable
    if request.user.is_authenticated and hasattr(request.user, 'estimator'):
        estimator_trades = request.user.estimator.trades
        if estimator_trades:
            # Ensure we only show job types this estimator is allowed to handle
            qs = qs.filter(job_type__in=estimator_trades)

    clients = (
        qs.values('client_name', 'job_type', 'client_id')
        .distinct()[:10]
    )

    results = []
    seen = set()

    for c in clients:
        job_type = c['job_type']
        client_id = c.get('client_id', '')

        # Fix Job Type based on Client ID prefix if available
        # R- -> RENDERING, P- -> PAINTING, T- -> TILING, C- -> CLADDING
        if client_id:
            msg = client_id.upper()
            if msg.startswith('R-'):
                job_type = 'RENDERING'
            elif msg.startswith('P-'):
                job_type = 'PAINTING'
            elif msg.startswith('T-'):
                job_type = 'TILING'
            elif msg.startswith('C-'):
                job_type = 'CLADDING'
        
        # Deduplicate manually since we might change job_type
        key = (c['client_name'], job_type)
        if key in seen:
            continue
        seen.add(key)

        results.append({
            'name': c['client_name'],
            'job_type': job_type,
            'display_text': f"{c['client_name']} ({job_type.title()})"
        })

    return JsonResponse(results, safe=False)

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
                wb = openpyxl.load_workbook(excel_file, data_only=True)
                ws = wb.active
                
                rows = list(ws.iter_rows(values_only=True))
                if not rows or len(rows) < 2:
                    messages.warning(request, "File appears to be empty or missing data.")
                    return redirect('client_codes')

                # Header detection logic
                header_row = rows[0]
                indices = {
                    'name': -1, 'addr': -1, 'job': -1, 'id': -1, 'prefix': -1,
                    'builder': -1, 'estimator': -1, 'status': -1, 
                    'due_date': -1, 'start_date': -1, 'comp_date': -1,
                    'quote_date': -1, 'invoice_status': -1, 'invoice_date': -1
                }
                
                for idx, cell in enumerate(header_row):
                    if not cell: continue
                    h = str(cell).strip().lower()
                    
                    # More specific matches first
                    if 'client name' in h: indices['name'] = idx
                    elif 'client id' in h or ('code' in h and 'cust' not in h): indices['id'] = idx
                    elif 'job prefix' in h: indices['prefix'] = idx
                    elif 'invoice status' in h: indices['invoice_status'] = idx
                    elif 'invoice date' in h: indices['invoice_date'] = idx
                    elif 'client due' in h: indices['due_date'] = idx
                    elif 'due date' in h: indices['due_date'] = idx
                    elif 'start date' in h: indices['start_date'] = idx
                    elif 'comp' in h and 'date' in h: indices['comp_date'] = idx
                    elif 'quote' in h and 'date' in h: indices['quote_date'] = idx
                    
                    # General matches
                    elif 'status' in h: indices['status'] = idx
                    elif 'digit 1' in h or 'trade' in h or 'type' in h or 'job' in h: indices['job'] = idx
                    elif 'address' in h: indices['addr'] = idx
                    elif 'builder' in h: indices['builder'] = idx
                    elif 'estimator' in h or 'assigned' in h: indices['estimator'] = idx
                    elif 'start' in h: indices['start_date'] = idx
                    elif 'comp' in h or 'finish' in h: indices['comp_date'] = idx
                    elif 'quote' in h: indices['quote_date'] = idx

                # Fallback core fields
                if indices['name'] == -1: indices['name'] = 0
                if indices['addr'] == -1 and len(header_row) > 1: indices['addr'] = 1
                if indices['job'] == -1 and len(header_row) > 2: indices['job'] = 2

                count = 0
                error_count = 0
                created_count = 0
                
                # Iterate data rows
                for row in rows[1:]:
                    try:
                        if not any(row): continue

                        def get_val(key):
                            idx = indices.get(key, -1)
                            if idx >= 0 and idx < len(row) and row[idx] is not None:
                                return str(row[idx]).strip()
                            return ""

                        def get_raw(key):
                            idx = indices.get(key, -1)
                            if idx >= 0 and idx < len(row):
                                return row[idx]
                            return None

                        client_name = get_val('name')
                        if not client_name: continue # Required field
                        
                        client_id = get_val('id')
                        job_prefix = get_val('prefix')
                        
                        if not client_id and job_prefix:
                            client_id = f"{job_prefix}0000" if job_prefix.endswith('-') else f"{job_prefix}-0000"

                        address = get_val('addr') or "Imported Address"
                        
                        job_type_raw = get_val('job').strip().upper()
                        job_type = 'OTHERS'
                        if 'TILE' in job_type_raw or job_type_raw.startswith('T'):
                            job_type = 'TILING'
                        elif 'PAINT' in job_type_raw or job_type_raw.startswith('P'):
                            job_type = 'PAINTING'
                        elif 'RENDER' in job_type_raw or job_type_raw.startswith('R'):
                            job_type = 'RENDERING'
                        elif 'CLAD' in job_type_raw or job_type_raw.startswith('C'):
                            job_type = 'CLADDING'
                        elif job_prefix:
                            p = job_prefix.upper()
                            if p.startswith('P'): job_type = 'PAINTING'
                            elif p.startswith('T'): job_type = 'TILING'
                            elif p.startswith('R'): job_type = 'RENDERING'
                            elif p.startswith('C'): job_type = 'CLADDING'

                        # Status normalization
                        status_raw = get_val('status').upper()
                        status = 'PENDING'
                        if 'PROGRESS' in status_raw or 'PROG' in status_raw: status = 'IN_PROGRESS'
                        elif 'COMP' in status_raw or 'DONE' in status_raw: status = 'COMPLETED'
                        elif 'HOLD' in status_raw: status = 'ON_HOLD'
                        elif 'CAN' in status_raw: status = 'CANCELLED'

                        # Invoice Status normalization
                        inv_status_raw = get_val('invoice_status').upper()
                        inv_status = 'NOT_SENT'
                        if 'SENT' in inv_status_raw: inv_status = 'SENT'
                        elif 'PAID' in inv_status_raw: inv_status = 'PAID'
                        elif 'OVER' in inv_status_raw: inv_status = 'OVERDUE'

                        # Estimator lookup
                        est_name = get_val('estimator')
                        estimator = None
                        if est_name:
                            estimator = Estimator.objects.filter(name__iexact=est_name).first()

                        # Date parsing
                        client_due_date = parse_date(get_raw('due_date'))
                        start_date = parse_date(get_raw('start_date'))
                        comp_date = parse_date(get_raw('comp_date'))
                        quote_date = parse_date(get_raw('quote_date'))
                        invoice_date = parse_date(get_raw('invoice_date'))

                        # Determine display name for "Assigned To" text column
                        display_name = est_name or "Imported"
                        # If we have full details, don't use "Bulk Import" name so it shows in dashboard
                        # unless it's clearly just a code import (missing most fields)
                        import_name = display_name
                        if not any([status_raw, est_name, comp_date, invoice_date]):
                            import_name = "Bulk Import"

                        # Create Estimation
                        Estimation.objects.create(
                            client_id=client_id,
                            client_name=client_name,
                            address=address,
                            job_type=job_type,
                            builder_name=get_val('builder'),
                            name=import_name,
                            assigned_to=estimator,
                            status=status,
                            invoice_status=inv_status,
                            client_due_date=client_due_date,
                            estimation_start_date=start_date,
                            estimation_completion_date=comp_date,
                            quotation_sent_date=quote_date,
                            invoice_date=invoice_date,
                            description=f"Imported from {excel_file.name}",
                        )
                        created_count += 1
                        count += 1
                    except Exception as row_error:
                        print(f"Row Error: {row_error}")
                        error_count += 1
                        continue

                if created_count > 0:
                    messages.success(request, f"Successfully imported {created_count} estimations.")
                elif error_count > 0:
                    messages.warning(request, f"Import finished but {error_count} rows failed. No records added.")
                else:
                    messages.info(request, "No data found in the file to import.")
                    
                return redirect('dashboard') # Redirect to main dashboard to see results
            except Exception as e:
                print(f"Import Error: {e}")
                messages.error(request, f"Critical Import Error: {str(e)}")
                return redirect('client_codes')
    
    return redirect('client_codes')

@login_required
def historical_jobs_list(request):
    jobs = HistoricalJob.objects.all().order_by('-date_completed')
    
    q = request.GET.get('q', '').strip()
    job_type = request.GET.get('job_type')
    
    if q:
        jobs = jobs.filter(
            Q(client_name__icontains=q) |
            Q(job_number__icontains=q) |
            Q(address__icontains=q) |
            Q(description__icontains=q)
        )
    
    if job_type:
        jobs = jobs.filter(job_type=job_type)
        
    return render(request, 'solution/historical_jobs_list.html', {'jobs': jobs})

@login_required
def import_historical_jobs(request):
    if request.method == 'POST':
        excel_file = request.FILES.get('file')
        if not excel_file:
            messages.error(request, "Please select an Excel file.")
            return redirect('historical_jobs_list')
            
        try:
            wb = openpyxl.load_workbook(excel_file)
            ws = wb.active
            rows = list(ws.iter_rows(values_only=True))
            
            if not rows or len(rows) < 2:
                messages.warning(request, "File is empty.")
                return redirect('historical_jobs_list')
                
            header_row = rows[0]
            indices = {
                'client': -1, 'address': -1, 'type': -1, 'number': -1, 'date': -1, 'desc': -1
            }
            
            for i, h in enumerate(header_row):
                if not h: continue
                h = str(h).lower()
                if 'client' in h: indices['client'] = i
                elif 'address' in h: indices['address'] = i
                elif 'type' in h: indices['type'] = i
                elif 'job' in h and ('number' in h or '#' in h): indices['number'] = i
                elif 'date' in h or 'completed' in h: indices['date'] = i
                elif 'desc' in h: indices['desc'] = i

            count = 0
            for row in rows[1:]:
                def val(key):
                    idx = indices[key]
                    if idx != -1 and idx < len(row):
                        return row[idx]
                    return None

                client_name = val('client')
                if not client_name: continue
                
                jt_raw = str(val('type') or '').upper()
                job_type = 'OTHERS'
                if 'PAINT' in jt_raw or jt_raw == 'P': job_type = 'PAINTING'
                elif 'TILE' in jt_raw or jt_raw == 'T': job_type = 'TILING'
                elif 'RENDER' in jt_raw or jt_raw == 'R': job_type = 'RENDERING'
                elif 'CLAD' in jt_raw or jt_raw == 'C': job_type = 'CLADDING'

                dt = val('date')
                if dt and not isinstance(dt, (datetime.date, datetime.datetime)):
                    dt = None

                HistoricalJob.objects.create(
                    client_name=str(client_name),
                    address=str(val('address') or ''),
                    job_type=job_type,
                    job_number=str(val('number') or ''),
                    date_completed=dt,
                    description=str(val('desc') or ''),
                    import_source=excel_file.name
                )
                count += 1
                
            messages.success(request, f"Successfully imported {count} historical jobs.")
            
        except Exception as e:
            messages.error(request, f"Error during import: {e}")
            
    return redirect('historical_jobs_list')
