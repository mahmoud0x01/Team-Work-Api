
# Task Management System Documentation

## Overview
This task management system provides comprehensive features for creating, organizing, and tracking tasks within projects.

## Features

### 1. Task Properties
Each task includes:
- **Title**: Task name (required)
- **Description**: Detailed task description (optional)
- **Assignee**: User assigned to complete the task (optional)
- **Due Date**: Deadline for task completion (optional)
- **Priority**: Task priority level (low, medium, high, urgent)
- **Status**: Current task state (new, todo, in_progress, review, done)
- **Creator**: User who created the task
- **Project**: Project the task belongs to

### 2. Task Priority Levels
- `LOW`: Low priority tasks
- `MEDIUM`: Medium priority tasks (default)
- `HIGH`: High priority tasks
- `URGENT`: Urgent tasks requiring immediate attention

### 3. Task Status
- `NEW`: Newly created task
- `TODO`: Task ready to be started
- `IN_PROGRESS`: Task currently being worked on
- `REVIEW`: Task completed and under review
- `DONE`: Task completed and approved

### 4. Task Relationships

#### Parent-Child Relationships (Subtasks)
Break down large tasks into smaller, manageable subtasks.

**Example:**
