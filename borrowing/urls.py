from django.urls import path
from . import views

app_name = 'borrowing'

urlpatterns = [
    path('request/item/<slug:slug>/', views.create_request_view, name='create_request'),
    path('request/<int:request_id>/', views.request_detail_view, name='request_detail'),
    path('request/<int:request_id>/<str:action>/', views.request_action_view, name='request_action'),
    path('request/<int:request_id>/handover/confirm/', views.confirm_handover_view, name='confirm_handover'),
    path('request/<int:request_id>/return/confirm/', views.confirm_return_view, name='confirm_return'),
    path('my-borrowings/', views.my_borrowings_view, name='my_borrowings'),
    path('requests-received/', views.requests_received_view, name='requests_received'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('passport/', views.passport_list_view, name='passport_list'),
]
