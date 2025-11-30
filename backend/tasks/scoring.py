from datetime import date, timedelta
from typing import List, Dict, Tuple

def calculate_urgency_score(due_date: date) -> float:
    """
    Calculate urgency score based on due date.
    Higher score means more urgent.
    """
    today = date.today()
    days_until_due = (due_date - today).days
    
    # Past due tasks get highest urgency
    if days_until_due < 0:
        # The more overdue, the higher the urgency
        return 100 + abs(days_until_due) * 5
    
    # Due today or very soon
    if days_until_due == 0:
        return 90
    elif days_until_due <= 1:
        return 80
    elif days_until_due <= 3:
        return 60
    elif days_until_due <= 7:
        return 40
    elif days_until_due <= 14:
        return 20
    else:
        # Not very urgent
        return 5

def calculate_effort_score(estimated_hours: float) -> float:
    """
    Calculate effort score.
    Lower effort gets higher score (quick wins).
    """
    if estimated_hours <= 1:
        return 50  # Quick win
    elif estimated_hours <= 3:
        return 30  # Medium effort
    elif estimated_hours <= 8:
        return 10  # High effort
    else:
        return 0   # Very high effort

def calculate_importance_score(importance: int) -> float:
    """
    Calculate importance score.
    Higher importance gets higher score.
    """
    return importance * 5  # Scale to make it comparable with other factors

def calculate_dependency_score(task_id: int, all_tasks: List[Dict], dependency_weights: Dict[int, int] = None) -> float:
    """
    Calculate dependency score.
    Tasks that block other important tasks get higher score.
    """
    if dependency_weights is None:
        dependency_weights = {}
    
    # Count how many tasks depend on this task
    blocking_count = 0
    for task in all_tasks:
        if task.get('id') != task_id and task_id in task.get('dependencies', []):
            blocking_count += 1
            # If this task has a dependency weight, add it
            if task.get('id') in dependency_weights:
                blocking_count += dependency_weights[task['id']] * 0.5
    
    # Return score based on how many tasks this blocks
    return blocking_count * 10

def detect_circular_dependencies(tasks: List[Dict]) -> List[Tuple[int, int]]:
    """
    Detect circular dependencies in tasks.
    Returns a list of tuples representing circular dependencies (task_id, dependency_id).
    """
    # Build adjacency list
    graph = {}
    for task in tasks:
        task_id = task.get('id')
        graph[task_id] = task.get('dependencies', [])
    
    # Detect cycles using DFS
    visited = set()
    recursion_stack = set()
    circular_deps = []
    
    def dfs(node, path):
        if node in recursion_stack:
            # Found a cycle
            idx = path.index(node)
            cycle = path[idx:]
            for i in range(len(cycle)):
                circular_deps.append((cycle[i], cycle[(i+1) % len(cycle)]))
            return True
        
        if node in visited:
            return False
        
        visited.add(node)
        recursion_stack.add(node)
        path.append(node)
        
        for neighbor in graph.get(node, []):
            if dfs(neighbor, path.copy()):
                return True
        
        recursion_stack.remove(node)
        return False
    
    for node in graph:
        if node not in visited:
            dfs(node, [])
    
    return circular_deps

def calculate_task_score(task: Dict, all_tasks: List[Dict], strategy: str = "smart_balance") -> Tuple[float, str]:
    """
    Calculate priority score for a task based on multiple factors.
    Returns a tuple of (score, explanation).
    
    Args:
        task: Dictionary representing a task
        all_tasks: List of all task dictionaries
        strategy: Scoring strategy to use
            - "fastest_wins": Prioritize low-effort tasks
            - "high_impact": Prioritize importance over everything
            - "deadline_driven": Prioritize based on due date
            - "smart_balance": Balance all factors (default)
    """
    try:
        # Extract task data
        task_id = task.get('id')
        title = task.get('title', 'Unknown')
        due_date = task.get('due_date')
        estimated_hours = task.get('estimated_hours', 1)
        importance = task.get('importance', 5)
        dependencies = task.get('dependencies', [])
        
        # Convert string date to date object if needed
        if isinstance(due_date, str):
            due_date = date.fromisoformat(due_date)
        
        # Calculate individual scores
        urgency_score = calculate_urgency_score(due_date)
        effort_score = calculate_effort_score(estimated_hours)
        importance_score = calculate_importance_score(importance)
        
        # Calculate dependency scores for all tasks
        dependency_weights = {}
        for t in all_tasks:
            t_id = t.get('id')
            t_importance = t.get('importance', 5)
            dependency_weights[t_id] = t_importance
        
        dependency_score = calculate_dependency_score(task_id, all_tasks, dependency_weights)
        
        # Apply strategy-specific weighting
        if strategy == "fastest_wins":
            # Prioritize low-effort tasks
            score = (effort_score * 3) + (urgency_score * 0.5) + (importance_score * 0.5) + (dependency_score * 0.5)
            explanation = f"Prioritized as a quick win (effort score: {effort_score:.1f})"
        elif strategy == "high_impact":
            # Prioritize importance over everything
            score = (importance_score * 3) + (urgency_score * 0.5) + (effort_score * 0.5) + (dependency_score * 0.5)
            explanation = f"Prioritized for high impact (importance: {importance}/10)"
        elif strategy == "deadline_driven":
            # Prioritize based on due date
            score = (urgency_score * 3) + (importance_score * 0.5) + (effort_score * 0.5) + (dependency_score * 0.5)
            explanation = f"Prioritized due to deadline (urgency score: {urgency_score:.1f})"
        else:  # "smart_balance"
            # Balance all factors
            score = urgency_score + importance_score + effort_score + dependency_score
            explanation_parts = []
            
            if urgency_score > 50:
                explanation_parts.append(f"very urgent (score: {urgency_score:.1f})")
            elif urgency_score > 20:
                explanation_parts.append(f"moderately urgent (score: {urgency_score:.1f})")
            
            if importance >= 8:
                explanation_parts.append(f"high importance ({importance}/10)")
            elif importance >= 5:
                explanation_parts.append(f"medium importance ({importance}/10)")
            
            if effort_score >= 40:
                explanation_parts.append("a quick win")
            
            if dependency_score > 0:
                explanation_parts.append(f"blocks {dependency_score/10:.0f} other tasks")
            
            if explanation_parts:
                explanation = "Prioritized because it's " + ", ".join(explanation_parts)
            else:
                explanation = "Standard priority task"
        
        return score, explanation
    
    except Exception as e:
        # Return a default score and explanation if something goes wrong
        return 0, f"Error calculating score: {str(e)}"

def analyze_tasks(tasks: List[Dict], strategy: str = "smart_balance") -> List[Dict]:
    """
    Analyze and score a list of tasks.
    Returns the tasks sorted by priority score.
    """
    # Detect circular dependencies
    circular_deps = detect_circular_dependencies(tasks)
    
    # Analyze each task
    analyzed_tasks = []
    for task in tasks:
        task_id = task.get('id')
        
        # Check if task is part of a circular dependency
        is_circular = any(dep[0] == task_id or dep[1] == task_id for dep in circular_deps)
        
        # Calculate score
        score, explanation = calculate_task_score(task, tasks, strategy)
        
        # Add score and explanation to task
        analyzed_task = task.copy()
        analyzed_task['score'] = score
        analyzed_task['explanation'] = explanation
        analyzed_task['is_circular'] = is_circular
        
        analyzed_tasks.append(analyzed_task)
    
    # Sort tasks by score (descending)
    analyzed_tasks.sort(key=lambda x: x.get('score', 0), reverse=True)
    
    return analyzed_tasks

def suggest_tasks(tasks: List[Dict], count: int = 3, strategy: str = "smart_balance") -> List[Dict]:
    """
    Suggest top tasks to work on today.
    """
    # Analyze tasks
    analyzed_tasks = analyze_tasks(tasks, strategy)
    
    # Return top tasks
    return analyzed_tasks[:count]