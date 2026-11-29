from django.urls import path
from . import views

app_name = 'listings'

urlpatterns = [
    path('explore/', views.explore_view, name='explore'),
    path('create/', views.item_create_view, name='create'),
    path('item/<slug:slug>/', views.item_detail_view, name='detail'),
    path('item/<slug:slug>/edit/', views.item_edit_view, name='edit'),
    path('item/<slug:slug>/delete/', views.item_delete_view, name='delete'),
    path('item/<slug:slug>/pause/', views.item_toggle_pause_view, name='toggle_pause'),
    path('item/<slug:slug>/save/', views.toggle_save_item_view, name='toggle_save'),
    path('my-listings/', views.my_listings_view, name='my_listings'),
    path('saved-items/', views.saved_items_view, name='saved_items'),
]
