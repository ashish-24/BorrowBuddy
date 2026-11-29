from django.urls import path
from . import views

app_name = 'ai_assistant'

urlpatterns = [
    path('', views.ai_hub_view, name='hub'),
    path('assistant/chat/', views.chat_assistant_api, name='chat_api'),
    path('assistant/history/', views.chat_history_api, name='chat_history'),
    path('assistant/reset/', views.chat_reset_api, name='chat_reset'),
    path('generate-listing/', views.generate_listing_api, name='generate_listing'),
    path('listing-writer/', views.listing_writer_api, name='listing_writer'),
    path('price-calculator/', views.price_calculator_api, name='price_calculator'),
    path('scan-and-find/', views.scan_and_find_view, name='scan_and_find'),
    path('scan-api/', views.scan_api_view, name='scan_api'),
    path('settings/', views.ai_settings_api, name='settings'),
    path('key/save/', views.api_key_save_view, name='key_save'),
    path('key/status/', views.api_key_status_view, name='key_status'),
]
