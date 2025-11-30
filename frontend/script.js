/**
 * @fileoverview This file contains all the client-side logic for the Smart Task Analyzer application.
 * It handles user input, communicates with the backend API, and dynamically renders the UI.
 * The code is structured for readability, maintainability, and adherence to best practices.
 */

// =================================================================================
// GLOBAL STATE & DOM REFERENCES
// =================================================================================

document.addEventListener('DOMContentLoaded', () => {
    // --- DOM Element References ---
    // Using 'document' is the correct and standard way to reference the global document object.
    const formTab = document.getElementById('form-tab');
    const jsonTab = document.getElementById('json-tab');
    const formInputPanel = document.getElementById('form-input-panel');
    const jsonInputPanel = document.getElementById('json-input-panel');

    const taskForm = document.getElementById('task-form');
    const formSubmitBtn = document.getElementById('form-submit-btn');
    const loadJsonBtn = document.getElementById('load-json-btn');
    const analyzeBtn = document.getElementById('analyze-btn');
    const suggestBtn = document.getElementById('suggest-btn');
    const strategySelect = document.getElementById('strategy');
    const importanceSlider = document.getElementById('importance');
    const importanceValue = document.getElementById('importance-value');

    const loadingIndicator = document.getElementById('loading');
    const errorMessage = document.getElementById('error-message');
    const resultsContainer = document.getElementById('results-container');

    // --- Application State ---
    // A single source of truth for the application's state.
    let tasks = []; // Holds the list of tasks fetched from the database.
    let editingTaskId = null; // Stores the ID of the task currently being edited, or null if creating.

    // --- Initialization ---
    /**
     * Initializes the application by setting up event listeners and performing the initial data load.
     */
    function initializeApp() {
        setupEventListeners();
        updateImportanceValue();
        fetchAndDisplayTasks(); // Load all tasks from the database on the initial page load.
    }

    // =================================================================================
    // API INTERACTION FUNCTIONS
    // =================================================================================

    /**
     * Fetches a list of tasks from the database based on a sorting strategy.
     * @param {string} strategy - The sorting strategy to use (e.g., 'smart_balance').
     */
    async function fetchAndDisplayTasks(strategy = 'smart_balance') {
        showLoadingState(true);
        try {
            const response = await fetch(`http://127.0.0.1:8000/api/tasks/list/?strategy=${strategy}`);
            if (!response.ok) throw new Error(`Server error: ${response.statusText}`);
            
            // Update the global state with the fetched data.
            tasks = await response.json();
            displayResults(tasks);

        } catch (error) {
            showErrorMessage(`Failed to load tasks: ${error.message}`);
        } finally {
            showLoadingState(false);
        }
    }

    /**
     * Handles the submission of the task form for both creating and updating tasks.
     * It checks if we are in 'edit mode' and sends a PUT or POST request accordingly.
     */
    async function handleFormSubmit(event) {
        event.preventDefault();
        if (!validateForm()) return;

        const newTaskData = {
            title: document.getElementById('title').value,
            due_date: document.getElementById('due_date').value,
            estimated_hours: parseFloat(document.getElementById('estimated_hours').value),
            importance: parseInt(document.getElementById('importance').value),
            dependencies: parseDependencies(document.getElementById('dependencies').value)
        };

        showLoadingState(true);
        const isEditing = editingTaskId !== null;
        const url = isEditing ? `http://127.0.0.1:8000/api/tasks/${editingTaskId}/` : 'http://127.0.0.1:8000/api/tasks/';
        const method = isEditing ? 'PUT' : 'POST';

        try {
            const response = await fetch(url, {
                method: method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(newTaskData)
            });
            
            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.error || `Server error: ${response.statusText}`);
            }

            const successMessage = isEditing ? 'Task updated successfully!' : 'Task created successfully!';
            showSuccessMessage(successMessage);
            resetForm();
            // After creating/updating, refresh the task list to show the new task.
            fetchAndDisplayTasks(strategySelect.value); // Refresh the list from the database.

        } catch (error) {
            showErrorMessage(`Failed to save task: ${error.message}`);
        } finally {
            showLoadingState(false);
        }
    }

    /**
     * Parses tasks from a JSON textarea and creates each one in the database.
     * @returns {Promise<void>}
     */
    async function loadTasksFromJson() {
        const jsonText = document.getElementById('json-tasks').value;
        let tasksToCreate;

        try {
            tasksToCreate = JSON.parse(jsonText);
            if (!Array.isArray(tasksToCreate)) {
                throw new Error('Input must be a JSON array of tasks.');
            }
        } catch (error) {
            showErrorMessage(`Error parsing JSON: ${error.message}`);
            return;
        }

        if (tasksToCreate.length === 0) {
            showErrorMessage('JSON array is empty.');
            return;
        }

        showLoadingState(true);
        let successCount = 0;

        for (const task of tasksToCreate) {
            try {
                const response = await fetch('http://127.0.0.1:8000/api/tasks/', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(task)
                });

                if (response.ok) {
                    successCount++;
                } else {
                    const errorData = await response.json();
                    console.error(`Failed to create task "${task.title}":`, errorData.error || response.statusText);
                }
            } catch (error) {
                console.error(`Network error creating task "${task.title}":`, error.message);
            }
        }

        document.getElementById('json-tasks').value = '';
        
        if (successCount > 0) {
            showSuccessMessage(`${successCount} task(s) loaded successfully!`);
            // Go back to the first page to see the newly added tasks.
            fetchAndDisplayTasks(1, AppState.pagination.pageSize);
        } else {
            showErrorMessage('Could not load any tasks. Check console for details.');
        }
        
        showLoadingState(false);
    }

    /**
     * Fetches and displays the top 3 suggested tasks from the API.
     */
    async function getSuggestedTasks() {
        const strategy = strategySelect.value;
        showLoadingState(true);
        try {
            const response = await fetch(`http://127.0.0.1:8000/api/tasks/suggest/?strategy=${strategy}&count=3`);
            if (!response.ok) throw new Error(`Server error: ${response.statusText}`);

            const suggestedTasks = await response.json();
            displayResults(suggestedTasks, true); // 'true' indicates it's a suggestion list.

        } catch (error) {
            showErrorMessage(`Failed to get suggestions: ${error.message}`);
        } finally {
            showLoadingState(false);
        }
    }

    /**
     * Deletes a task from the database after user confirmation.
     * @param {number} taskId - The ID of the task to delete.
     */
    async function deleteTask(taskId) {
        const taskToDelete = tasks.find(t => t.id === parseInt(taskId));
        if (!taskToDelete) return; // Should not happen, but good practice.

        const taskTitle = taskToDelete.title;
        if (!confirm(`Are you sure you want to delete "${taskTitle}"?`)) {
            return;
        }

        showLoadingState(true);
        try {
            const response = await fetch(`http://127.0.0.1:8000/api/tasks/${taskId}/`, {
                method: 'DELETE'
            });

            if (!response.ok) {
                throw new Error(`Server error: ${response.statusText}`);
            }

            showSuccessMessage('Task deleted successfully!');
            // Refresh the current page to show the updated list.
            fetchAndDisplayTasks(AppState.pagination.currentPage, AppState.pagination.pageSize);

        } catch (error) {
            showErrorMessage(`Failed to delete task: ${error.message}`);
        } finally {
            showLoadingState(false);
        }
    }

    // =================================================================================
    // UI HELPER FUNCTIONS
    // =================================================================================

    /**
     * Sets up all event listeners for the application.
     * Uses event delegation for dynamically created 'Edit' and 'Delete' buttons.
     */
    function setupEventListeners() {
        // --- Tab Switching ---
        formTab.addEventListener('click', () => switchTab('form'));
        jsonTab.addEventListener('click', () => switchTab('json'));
        
        // --- Form and Action Button Listeners ---
        importanceSlider.addEventListener('input', updateImportanceValue);
        taskForm.addEventListener('submit', handleFormSubmit);
        loadJsonBtn.addEventListener('click', loadTasksFromJson);
        analyzeBtn.addEventListener('click', () => fetchAndDisplayTasks(strategySelect.value));
        suggestBtn.addEventListener('click', getSuggestedTasks);

        // --- Event Delegation for Edit/Delete Buttons ---
        resultsContainer.addEventListener('click', (event) => {
            const clickedEditBtn = event.target.closest('.btn-edit');
            const clickedDeleteBtn = event.target.closest('.btn-delete');

            if (clickedEditBtn) {
                const taskId = clickedEditBtn.getAttribute('data-task-id');
                showEditForm(taskId);
            } else if (clickedDeleteBtn) {
                const taskId = clickedDeleteBtn.getAttribute('data-task-id');
                event.stopPropagation();
                deleteTask(taskId);
            }
        });
    }

    /**
     * Switches the active input tab between 'Form' and 'JSON'.
     * @param {'form' | 'json'} tabName - The name of the tab to activate.
     */
    function switchTab(tabName) {
        const isFormTab = tabName === 'form';
        formTab.classList.toggle('active', isFormTab);
        jsonTab.classList.toggle('active', !isFormTab);
        formInputPanel.classList.toggle('active', isFormTab);
        jsonInputPanel.classList.toggle('active', !isFormTab);
    }

    /**
     * Validates the task form input fields.
     * @returns {boolean} - True if the form is valid, false otherwise.
     */
    function validateForm() {
        const title = document.getElementById('title').value;
        const dueDate = document.getElementById('due_date').value;
        const estimatedHours = document.getElementById('estimated_hours').value;

        if (!title) {
            showErrorMessage('Task title is required.');
            return false;
        }
        if (!dueDate) {
            showErrorMessage('Due date is required.');
            return false;
        }
        if (!estimatedHours || estimatedHours <= 0) {
            showErrorMessage('Estimated hours must be a positive number.');
            return false;
        }
        showErrorMessage(''); // Clear previous errors.
        return true;
    }

    /**
     * Updates the displayed importance value when the slider is moved.
     */
    function updateImportanceValue() {
        importanceValue.textContent = importanceSlider.value;
    }

    /**
     * Parses a comma-separated string of dependency IDs into an array of numbers.
     * @param {string} input - The string to parse.
     * @returns {number[]} - An array of dependency IDs.
     */
    function parseDependencies(input) {
        if (!input.trim()) return [];
        return input.split(',').map(id => parseInt(id.trim())).filter(id => !isNaN(id));
    }
    
    // =================================================================================
    // RENDERING FUNCTIONS
    // =================================================================================

    /**
     * Renders the list of tasks in the output section.
     * @param {Array<Object>} tasksToDisplay - The tasks to render.
     * @param {boolean} [isSuggestion=false] - Flag to change the heading for suggestions.
     */
    function displayResults(tasksToDisplay, isSuggestion = false) {
        if (!tasksToDisplay || tasksToDisplay.length === 0) {
            resultsContainer.innerHTML = `<p class="empty-state">No tasks found.</p>`;
            return;
        }
        
        const tasksToShow = isSuggestion ? tasksToDisplay.slice(0, 3) : tasksToDisplay;
        const headingText = isSuggestion ? 'Top 3 Suggested Tasks' : `All Tasks (${tasksToShow.length})`;

        let html = `<h3>${headingText}</h3>`;
        tasksToShow.forEach(task => {
            // Determine priority class for color-coding.
            const priorityClass = getPriorityClass(task.score);
            const formattedDate = new Date(task.due_date).toLocaleDateString();
            
            html += `
                <div class="task-card ${priorityClass}">
                    <div class="task-header">
                        <div class="task-title">${task.title}</div>
                        <div class="task-score">Score: ${task.score.toFixed(1)}</div>
                    </div>
                    <div class="task-details">
                        <div class="task-detail"><span class="task-detail-label">Due:</span> ${formattedDate}</div>
                        <div class="task-detail"><span class="task-detail-label">Effort:</span> ${task.estimated_hours}h</div>
                        <div class="task-detail"><span class="task-detail-label">Importance:</span> ${task.importance}/10</div>
                        <div class="task-detail"><span class="task-detail-label">Dependencies:</span> ${task.dependencies.length > 0 ? task.dependencies.join(', ') : 'None'}</div>
                    </div>
                    <div class="task-explanation">${task.explanation}</div>
                    ${task.is_circular ? '<div class="circular-dependency-warning">⚠️ This task is part of a circular dependency.</div>' : ''}
                    <div class="task-actions">
                        <button class="btn btn-edit" data-task-id="${task.id}">Edit</button>
                        <button class="btn btn-delete" data-task-id="${task.id}">Delete</button>
                    </div>
                </div>
            `;
        });
        
        resultsContainer.innerHTML = html;
    }
    
    /**
     * Determines the CSS class for a task based on its score for color-coding.
     * @param {number} score - The calculated priority score of the task.
     * @returns {string} - The CSS class corresponding to the priority level.
     */
    function getPriorityClass(score) {
        if (score >= 70) return 'high-priority'; // Red for High
        if (score >= 40) return 'medium-priority'; // Yellow for Medium
        return 'low-priority'; // Green for Low
    }
    
    // =================================================================================
    // UI STATE MANAGEMENT FUNCTIONS
    // =================================================================================

    /**
     * Toggles the loading indicator and clears any previous error messages.
     * @param {boolean} isLoading - True to show the loader, false to hide it.
     */
    function showLoadingState(isLoading) {
        loadingIndicator.classList.toggle('hidden', !isLoading);
        errorMessage.classList.add('hidden');
    }
    
    /**
     * Displays an error message to the user.
     * @param {string} message - The error message to display.
     */
    function showErrorMessage(message) {
        errorMessage.textContent = message;
        errorMessage.classList.remove('hidden');
    }

    /**
     * Displays a temporary success message to the user.
     * @param {string} message - The success message to display.
     */
    function showSuccessMessage(message) {
        const successDiv = document.createElement('div');
        successDiv.className = 'success-message';
        successDiv.style.cssText = 'background-color: #d4edda; color: #155724; padding: 15px; border-radius: 5px; margin-bottom: 20px;';
        successDiv.textContent = message;
        errorMessage.parentNode.insertBefore(successDiv, errorMessage);
        setTimeout(() => successDiv.remove(), 3000);
    }

    /**
     * Populates the form fields with the data of a task to be edited.
     * Switches the UI to 'edit mode'.
     * @param {number} taskId - The ID of the task to edit.
     */
    function showEditForm(taskId) {
        const taskToEdit = tasks.find(t => t.id === parseInt(taskId));
        if (!taskToEdit) {
            showErrorMessage('Could not find task to edit.');
            return;
        }

        // Populate form fields with the task's data.
        document.getElementById('title').value = taskToEdit.title;
        document.getElementById('due_date').value = taskToEdit.due_date;
        document.getElementById('estimated_hours').value = taskToEdit.estimated_hours;
        document.getElementById('importance').value = taskToEdit.importance;
        document.getElementById('dependencies').value = taskToEdit.dependencies.join(', ');
        updateImportanceValue();

        // Set the application to edit mode.
        editingTaskId = parseInt(taskId);
        formSubmitBtn.textContent = 'Update Task';
        formSubmitBtn.className = 'btn btn-warning'; // Change button color to indicate edit mode.

        // Switch to the form tab and scroll to the top.
        switchTab('form');
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    /**
     * Resets the form to its default 'create' state.
     */
    function resetForm() {
        taskForm.reset();
        updateImportanceValue();
        editingTaskId = null;
        formSubmitBtn.textContent = 'Add Task';
        formSubmitBtn.className = 'btn'; // Reset button color.
    }

    // --- Start the application ---
    initializeApp();
});