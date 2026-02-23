from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.estimator_dashboard, name='estimator_dashboard'),
    path('login/', auth_views.LoginView.as_view(template_name='solution/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('dashboard/', views.estimator_dashboard, name='dashboard'),
    path('estimations/create/', views.create_estimation, name='create_estimation'), 
    path('ajax/client-search/', views.client_search, name='client_search'),
    path('estimations/<int:pk>/update/', views.update_estimation, name='update_estimation'),
    path('estimations/<int:pk>/logs/', views.estimation_logs, name='estimation_logs'),
    path('client-codes/', views.client_codes, name='client_codes'),
    path('client-codes/', views.client_codes, name='client_codes'),
    path('import-clients/', views.import_clients, name='import_clients'),
    path('historical-jobs/', views.historical_jobs_list, name='historical_jobs_list'),
    path('import-historical/', views.import_historical_jobs, name='import_historical_jobs'),
    path('admin/automation-control/', views.toggle_automation, name='admin_automation_control'),
]
