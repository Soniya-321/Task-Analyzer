from django.urls import path
from . import views

urlpatterns = [
    # The original URL for creating a task now points to the new view
    path('', views.task_create_view, name='task-create'), 
    
    # A new URL for listing tasks
    path('list/', views.tasks_list_view, name='tasks-list'), 
    
    path('analyze/', views.analyze_tasks_view, name='analyze-tasks'),
    path('suggest/', views.suggest_tasks_view, name='suggest-tasks'),
    path('<int:task_id>/', views.task_detail_view, name='task-detail'),
]