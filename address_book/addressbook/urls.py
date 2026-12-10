from django.urls import path

from . import views

app_name = 'addressbook'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('api/intake/', views.intake_records, name='intake_records'),
    path('api/intake/<str:mongo_id>/retry/', views.retry_intake_record, name='retry_intake_record'),
    path('api/pipeline/status/', views.pipeline_status, name='pipeline_status'),
    path('api/pipeline/trigger/', views.trigger_pipeline, name='trigger_pipeline'),
    path('api/contacts/', views.contacts_list, name='contacts_list'),
    path('api/contacts/<int:contact_id>/', views.contact_detail, name='contact_detail'),
    path('api/contacts/<int:contact_id>/addresses/', views.add_address_for_contact, name='add_address_for_contact'),
]

