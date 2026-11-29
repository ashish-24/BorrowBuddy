from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('how-it-works/', views.how_it_works_view, name='how_it_works'),
    path('about/', views.about_view, name='about'),
    path('safety-guidelines/', views.safety_guidelines_view, name='safety_guidelines'),
    path('community-rules/', views.community_rules_view, name='community_rules'),
    path('contact/', views.contact_view, name='contact'),
    path('privacy-policy/', views.privacy_policy_view, name='privacy_policy'),
    path('terms/', views.terms_view, name='terms'),
    path('impact/', views.impact_tracker_view, name='impact'),
    path('my-impact/', views.impact_tracker_view, name='my_impact'),
]
