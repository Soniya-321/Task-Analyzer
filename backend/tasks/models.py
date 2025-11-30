from django.db import models
from django.core.exceptions import ValidationError

class Task(models.Model):
    title = models.CharField(max_length=200)
    due_date = models.DateField()
    estimated_hours = models.IntegerField(default=1)
    importance = models.IntegerField(default=5)  # Scale 1-10
    dependencies = models.JSONField(default=list, blank=True)  # List of task IDs
    
    def clean(self):
        # Validate importance is between 1 and 10
        if not (1 <= self.importance <= 10):
            raise ValidationError({'importance': 'Importance must be between 1 and 10'})
        
        # Validate estimated_hours is positive
        if self.estimated_hours <= 0:
            raise ValidationError({'estimated_hours': 'Estimated hours must be positive'})
    
    def __str__(self):
        return self.title