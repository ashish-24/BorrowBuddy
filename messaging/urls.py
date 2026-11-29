from django.urls import path
from . import views

app_name = 'messaging'

urlpatterns = [
    path('', views.inbox_view, name='inbox'),
    path('<int:conversation_id>/', views.conversation_view, name='conversation'),
    path('<int:conversation_id>/send/', views.send_message_api, name='send_api'),
    path('<int:conversation_id>/poll/', views.poll_messages_api, name='poll_api'),
    path('start/<str:username>/', views.start_chat_view, name='start_chat'),
]
