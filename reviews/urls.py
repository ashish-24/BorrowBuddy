from django.urls import path
from . import views

app_name = 'reviews'

urlpatterns = [
    path('request/<int:request_id>/leave/', views.leave_review_view, name='leave_review'),
]
