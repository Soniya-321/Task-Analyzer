from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.views.decorators.csrf import csrf_exempt # <-- IMPORT THIS
from .models import Task
from .serializers import TaskSerializer
from .scoring import analyze_tasks, suggest_tasks
from datetime import date
import json

# This view handles POST requests to create a new task
@csrf_exempt
@api_view(['POST'])
def task_create_view(request):
    """
    Create a new task.
    """
    try:
        # The rest of your code remains the same
        serializer = TaskSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        return Response(
            {"error": str(e)}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# This view handles GET requests to list all tasks
@api_view(['GET'])
def tasks_list_view(request):
    """
    Get all tasks, analyzed and sorted by priority.
    """
    try:
        # Get strategy from query params, default to "smart_balance"
        strategy = request.query_params.get('strategy', 'smart_balance')
        
        # Validate strategy
        valid_strategies = ['fastest_wins', 'high_impact', 'deadline_driven', 'smart_balance']
        if strategy not in valid_strategies:
            strategy = 'smart_balance'
        
        # Get all tasks from database
        tasks_queryset = Task.objects.all()
        tasks = []
        
        for task in tasks_queryset:
            task_data = {
                'id': task.id,
                'title': task.title,
                'due_date': task.due_date.isoformat(),
                'estimated_hours': task.estimated_hours,
                'importance': task.importance,
                'dependencies': task.dependencies
            }
            tasks.append(task_data)
        
        # Analyze tasks
        analyzed_tasks = analyze_tasks(tasks, strategy)
        
        return Response(analyzed_tasks, status=status.HTTP_200_OK)
    
    except Exception as e:
        return Response(
            {"error": str(e)}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

# This view is for analyzing tasks from a raw JSON list (doesn't use the database)
@csrf_exempt # <-- ADD THIS DECORATOR
@api_view(['POST'])
def analyze_tasks_view(request):
    """
    Analyze and score a list of tasks.
    Accepts a list of tasks and returns them sorted by priority score.
    """
    try:
        # Get strategy from query params, default to "smart_balance"
        strategy = request.query_params.get('strategy', 'smart_balance')
        
        # Validate strategy
        valid_strategies = ['fastest_wins', 'high_impact', 'deadline_driven', 'smart_balance']
        if strategy not in valid_strategies:
            strategy = 'smart_balance'
        
        # Get tasks from request
        tasks = request.data
        
        # Validate that we received a list
        if not isinstance(tasks, list):
            return Response(
                {"error": "Expected a list of tasks"}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Analyze tasks
        analyzed_tasks = analyze_tasks(tasks, strategy)
        
        return Response(analyzed_tasks, status=status.HTTP_200_OK)
    
    except Exception as e:
        return Response(
            {"error": str(e)}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['GET'])
def suggest_tasks_view(request):
    """
    Suggest top tasks to work on today.
    Returns the top 3 tasks with explanations.
    """
    try:
        # Get strategy from query params, default to "smart_balance"
        strategy = request.query_params.get('strategy', 'smart_balance')
        
        # Validate strategy
        valid_strategies = ['fastest_wins', 'high_impact', 'deadline_driven', 'smart_balance']
        if strategy not in valid_strategies:
            strategy = 'smart_balance'
        
        # Get count from query params, default to 3
        try:
            count = int(request.query_params.get('count', 3))
            count = min(max(count, 1), 10)  # Limit between 1 and 10
        except ValueError:
            count = 3
        
        # Get all tasks from database
        tasks_queryset = Task.objects.all()
        tasks = []
        
        for task in tasks_queryset:
            task_data = {
                'id': task.id,
                'title': task.title,
                'due_date': task.due_date.isoformat(),
                'estimated_hours': task.estimated_hours,
                'importance': task.importance,
                'dependencies': task.dependencies
            }
            tasks.append(task_data)
        
        # If no tasks in database, return empty response
        if not tasks:
            return Response(
                {"message": "No tasks found in database"}, 
                status=status.HTTP_200_OK
            )
        
        # Suggest tasks
        suggested_tasks = suggest_tasks(tasks, count, strategy)
        
        return Response(suggested_tasks, status=status.HTTP_200_OK)
    
    except Exception as e:
        return Response(
            {"error": str(e)}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

# This view handles GET, PUT, DELETE for a single task instance
@csrf_exempt # <-- ADD THIS DECORATOR
@api_view(['GET', 'PUT', 'DELETE'])
def task_detail_view(request, task_id):
    """
    GET: Get a specific task
    PUT: Update a specific task
    DELETE: Delete a specific task
    """
    try:
        task = Task.objects.get(id=task_id)
    except Task.DoesNotExist:
        return Response(
            {"error": "Task not found"}, 
            status=status.HTTP_404_NOT_FOUND
        )
    
    if request.method == 'GET':
        serializer = TaskSerializer(task)
        return Response(serializer.data)
    
    elif request.method == 'PUT':
        try:
            serializer = TaskSerializer(task, data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    elif request.method == 'DELETE':
        try:
            task.delete()
            return Response(
                {"message": "Task deleted successfully"}, 
                status=status.HTTP_204_NO_CONTENT
            )
        
        except Exception as e:
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )