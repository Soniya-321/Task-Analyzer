from django.test import TestCase
from rest_framework.test import APITestCase
from django.urls import reverse
from rest_framework import status
from datetime import date, timedelta
from .models import Task
from .scoring import (
    calculate_urgency_score, 
    calculate_effort_score, 
    calculate_importance_score,
    calculate_dependency_score,
    detect_circular_dependencies,
    calculate_task_score,
    analyze_tasks,
    suggest_tasks
)

class ScoringAlgorithmTests(TestCase):
    """
    Test the core logic of the scoring algorithm.
    These tests do not use the database or API, they test the functions directly.
    """

    def setUp(self):
        # Set up some common dates for testing
        self.today = date.today()
        self.tomorrow = self.today + timedelta(days=1)
        self.next_week = self.today + timedelta(days=7)
        self.next_month = self.today + timedelta(days=30)
        self.yesterday = self.today - timedelta(days=1)
        self.last_week = self.today - timedelta(days=7)
        
        # Create a sample list of tasks for dependency testing
        self.sample_tasks = [
            {'id': 1, 'title': 'Task 1', 'importance': 5, 'dependencies': []},
            {'id': 2, 'title': 'Task 2', 'importance': 8, 'dependencies': [1]}, # Depends on 1
            {'id': 3, 'title': 'Task 3', 'importance': 6, 'dependencies': [1]}, # Depends on 1
            {'id': 4, 'title': 'Task 4', 'importance': 7, 'dependencies': []},
        ]

    def test_urgency_score_calculation(self):
        # Test overdue task
        self.assertGreater(calculate_urgency_score(self.yesterday), 100)
        
        # Test due today
        self.assertEqual(calculate_urgency_score(self.today), 90)
        
        # Test due tomorrow
        self.assertEqual(calculate_urgency_score(self.tomorrow), 80)
        
        # Test due next week
        self.assertEqual(calculate_urgency_score(self.next_week), 40)
        
        # Test due next month
        self.assertEqual(calculate_urgency_score(self.next_month), 5)

    def test_effort_score_calculation(self):
        # Test quick win (1 hour)
        self.assertEqual(calculate_effort_score(1), 50)
        
        # Test medium effort (3 hours)
        self.assertEqual(calculate_effort_score(3), 30)
        
        # Test high effort (8 hours)
        self.assertEqual(calculate_effort_score(8), 10)
        
        # Test very high effort (10 hours)
        self.assertEqual(calculate_effort_score(10), 0)

    def test_importance_score_calculation(self):
        # Test importance scores
        self.assertEqual(calculate_importance_score(1), 5)
        self.assertEqual(calculate_importance_score(5), 25)
        self.assertEqual(calculate_importance_score(10), 50)

    def test_dependency_score_calculation(self):
        # Task 1 blocks two other tasks (2 and 3)
        score = calculate_dependency_score(1, self.sample_tasks)
        self.assertEqual(score, 20) # 2 tasks * 10 points each
        
        # Task 4 blocks no other tasks
        score = calculate_dependency_score(4, self.sample_tasks)
        self.assertEqual(score, 0)

    def test_circular_dependency_detection(self):
        # Create tasks with circular dependencies: 1 -> 2 -> 3 -> 1
        tasks_with_circular = [
            {'id': 1, 'dependencies': [2]},
            {'id': 2, 'dependencies': [3]},
            {'id': 3, 'dependencies': [1]}
        ]
        
        circular_deps = detect_circular_dependencies(tasks_with_circular)
        self.assertGreater(len(circular_deps), 0)
        
        # Test tasks without circular dependencies
        circular_deps = detect_circular_dependencies(self.sample_tasks)
        self.assertEqual(len(circular_deps), 0)

    def test_analyze_tasks_sorting(self):
        tasks_to_analyze = [
            {'id': 1, 'title': 'Low Priority', 'due_date': (self.today + timedelta(days=10)).isoformat(), 'estimated_hours': 5, 'importance': 2, 'dependencies': []},
            {'id': 2, 'title': 'High Priority', 'due_date': self.yesterday.isoformat(), 'estimated_hours': 3, 'importance': 9, 'dependencies': []},
        ]
        
        analyzed_tasks = analyze_tasks(tasks_to_analyze)
        
        # Check that tasks are sorted by score (descending)
        self.assertGreater(analyzed_tasks[0]['score'], analyzed_tasks[1]['score'])
        self.assertEqual(analyzed_tasks[0]['title'], 'High Priority')
        
        # Check that each task has a score and explanation
        for task in analyzed_tasks:
            self.assertIn('score', task)
            self.assertIn('explanation', task)
            self.assertIn('is_circular', task)

    def test_scoring_strategies(self):
        task = {'id': 1, 'title': 'Test Task', 'due_date': self.next_week.isoformat(), 'estimated_hours': 1, 'importance': 5, 'dependencies': []}
        
        # Test fastest wins strategy
        score, _ = calculate_task_score(task, [task], "fastest_wins")
        # Score should be heavily influenced by effort score (50)
        self.assertGreater(score, 100)
        
        # Test high impact strategy
        score, _ = calculate_task_score(task, [task], "high_impact")
        # Score should be heavily influenced by importance score (5 * 5 = 25)
        self.assertGreater(score, 60)

class TaskAPITests(APITestCase):
    """
    Test the API endpoints to ensure they work correctly.
    """

    def test_create_task(self):
        """Test creating a new task via the API."""
        url = reverse('task-create')  # Uses the name from urls.py
        data = {
            "title": "New API Task",
            "due_date": (date.today() + timedelta(days=5)).isoformat(),
            "estimated_hours": 4,
            "importance": 7,
            "dependencies": []
        }
        response = self.client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Task.objects.count(), 1)
        self.assertEqual(Task.objects.get().title, 'New API Task')

    def test_get_all_tasks(self):
        """Test retrieving a list of all tasks."""
        # Create some tasks in the test database
        Task.objects.create(title="Task 1", due_date=date.today(), estimated_hours=2, importance=5)
        Task.objects.create(title="Task 2", due_date=date.today() + timedelta(days=1), estimated_hours=1, importance=8)
        
        url = reverse('tasks-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        # The API should return tasks sorted by score
        self.assertGreaterEqual(response.data[0]['score'], response.data[1]['score'])

    def test_analyze_tasks_api(self):
        """Test the analyze endpoint with a raw list of tasks."""
        url = reverse('analyze-tasks')
        data = [
            {"id": 1, "title": "API Test Task", "due_date": date.today().isoformat(), "estimated_hours": 3, "importance": 6, "dependencies": []}
        ]
        response = self.client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertIn('score', response.data[0])

    def test_get_single_task(self):
        """Test retrieving a single task by its ID."""
        task = Task.objects.create(title="Single Task", due_date=date.today(), estimated_hours=1, importance=5)
        url = reverse('task-detail', kwargs={'task_id': task.id})
        
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], 'Single Task')

    def test_update_task(self):
        """Test updating an existing task."""
        task = Task.objects.create(title="Old Title", due_date=date.today(), estimated_hours=1, importance=5)
        url = reverse('task-detail', kwargs={'task_id': task.id})
        data = {
            "title": "New Title",
            "due_date": task.due_date.isoformat(),
            "estimated_hours": 2,
            "importance": 8,
            "dependencies": []
        }
        response = self.client.put(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        task.refresh_from_db() # Reload the object from the database
        self.assertEqual(task.title, "New Title")
        self.assertEqual(task.importance, 8)

    def test_delete_task(self):
        """Test deleting a task."""
        task = Task.objects.create(title="To Delete", due_date=date.today(), estimated_hours=1, importance=5)
        url = reverse('task-detail', kwargs={'task_id': task.id})
        
        response = self.client.delete(url)
        
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Task.objects.count(), 0)

    def test_get_nonexistent_task_returns_404(self):
        """Test that trying to get a task that doesn't exist returns a 404 error."""
        url = reverse('task-detail', kwargs={'task_id': 999}) # Use an ID that doesn't exist
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
