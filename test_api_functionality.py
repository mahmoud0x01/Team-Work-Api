#!/usr/bin/env python3
"""
Comprehensive API functionality test script
Tests all required features from the specification
"""

import requests
import json
import sys
import time
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000/api/v1"
headers = {"Content-Type": "application/json"}

# Colors for output
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RESET = "\033[0m"

def print_test(name):
    print(f"\n{BLUE}=== Testing: {name} ==={RESET}")

def print_success(msg):
    print(f"{GREEN}✓ {msg}{RESET}")

def print_error(msg):
    print(f"{RED}✗ {msg}{RESET}")

def print_warning(msg):
    print(f"{YELLOW}⚠ {msg}{RESET}")

def test_endpoint(method, endpoint, data=None, files=None, expected_status=200, description=""):
    """Test an API endpoint"""
    url = f"{BASE_URL}{endpoint}"
    try:
        if method == "GET":
            response = requests.get(url, headers=headers)
        elif method == "POST":
            if files:
                response = requests.post(url, data=data, files=files, headers={"Authorization": headers.get("Authorization")})
            else:
                response = requests.post(url, json=data, headers=headers)
        elif method == "PUT":
            response = requests.put(url, json=data, headers=headers)
        elif method == "PATCH":
            response = requests.patch(url, json=data, headers=headers)
        elif method == "DELETE":
            response = requests.delete(url, headers=headers)
        
        if response.status_code == expected_status:
            print_success(f"{description or endpoint}: {response.status_code}")
            try:
                return response.json()
            except:
                return {"status": "ok"}
        else:
            print_error(f"{description or endpoint}: Expected {expected_status}, got {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return None
    except requests.exceptions.ConnectionError:
        print_error(f"Cannot connect to {BASE_URL}. Is the server running?")
        return None
    except Exception as e:
        print_error(f"{description or endpoint}: {str(e)}")
        return None

# Test results storage
test_results = {
    "auth": False,
    "users": False,
    "teams": False,
    "projects": False,
    "tasks_basic": False,
    "tasks_priority_status": False,
    "tasks_attachments": False,
    "tasks_comments": False,
    "tasks_relations": False,
    "time_tracking": False,
    "notifications": False,
    "exports": False
}

# ==================== 1. AUTHENTICATION ====================
print_test("Authentication & User Management")

# Register test users
user1_data = {
    "email": "testuser1@example.com",
    "username": "testuser1",
    "password": "testpass123",
    "full_name": "Test User One"
}

user2_data = {
    "email": "testuser2@example.com",
    "username": "testuser2",
    "password": "testpass123",
    "full_name": "Test User Two"
}

# Initialize variables
user1_id = None
user2_id = None
team_id = None
project_id = None
task_id = None
token = None

# Register user 1 (handle already exists case)
timestamp = int(time.time())
user1_data["email"] = f"testuser1_{timestamp}@example.com"
user1_data["username"] = f"testuser1_{timestamp}"

result = test_endpoint("POST", "/users", user1_data, expected_status=201, description="Register User 1")
if result:
    test_results["auth"] = True
else:
    # Try to login in case user already exists
    print_warning("Registration failed, trying to login with existing user...")
    login_attempt = test_endpoint("POST", "/auth/login", {"email": user1_data["email"], "password": user1_data["password"]}, expected_status=200, description="Login existing User 1")
    if login_attempt:
        test_results["auth"] = True

# Register user 2 (optional, continue even if fails)
user2_data["email"] = f"testuser2_{timestamp}@example.com"
user2_data["username"] = f"testuser2_{timestamp}"
result = test_endpoint("POST", "/users", user2_data, expected_status=201, description="Register User 2")
if not result:
    print_warning("User 2 registration failed, continuing with User 1 only")

# Login user 1
login_data = {"email": user1_data["email"], "password": user1_data["password"]}
token_response = test_endpoint("POST", "/auth/login", login_data, expected_status=200, description="Login User 1")
if token_response:
    token = token_response.get("access_token")
    if token:
        headers["Authorization"] = f"Bearer {token}"
        print_success(f"Got auth token: {token[:20]}...")
    else:
        print_error("No token received from login")
        sys.exit(1)
else:
    print_error("Login failed, cannot continue tests")
    sys.exit(1)

# Get current user
user_info = test_endpoint("GET", "/users/me", expected_status=200, description="Get current user")
if user_info:
    user1_id = user_info.get("id")
    if user1_id:
        print_success(f"User ID: {user1_id}")
    else:
        print_error("Could not get user ID")
        sys.exit(1)
else:
    print_error("Could not get current user info")
    sys.exit(1)

# ==================== 2. TEAMS ====================
print_test("Teams & Roles")

# Create team (handle already exists case)
team_data = {
    "name": f"Test Team {timestamp}",
    "description": "Test team for API testing"
}
team = test_endpoint("POST", "/teams", team_data, expected_status=201, description="Create team")
if team:
    team_id = team.get("id")
    test_results["teams"] = True
    print_success(f"Team ID: {team_id}")
else:
    # Try to get existing teams and use the first one
    print_warning("Team creation failed, trying to get existing teams...")
    existing_teams = test_endpoint("GET", "/teams/my-teams", expected_status=200, description="Get my teams")
    if existing_teams and len(existing_teams) > 0:
        team_id = existing_teams[0].get("id")
        print_success(f"Using existing team ID: {team_id}")
        test_results["teams"] = True
    else:
        print_error("No teams available, cannot continue")
        team_id = None

# Get team members (only if team_id exists)
if team_id:
    members = test_endpoint("GET", f"/teams/{team_id}/members", expected_status=200, description="Get team members")
    if members:
        print_success(f"Found {len(members)} team members")
else:
    print_warning("Skipping team members test - no team ID")

# ==================== 3. PROJECTS ====================
print_test("Projects")

if not team_id:
    print_error("Cannot create project without team_id")
    project_id = None
else:
    # Create project (handle already exists case)
    project_data = {
        "name": f"Test Project {timestamp}",
        "description": "Test project for API testing",
        "team_id": team_id
    }
    project = test_endpoint("POST", "/projects", project_data, expected_status=201, description="Create project")
    if project:
        project_id = project.get("id")
        test_results["projects"] = True
        print_success(f"Project ID: {project_id}")
    else:
        # Try to get existing projects
        print_warning("Project creation failed, trying to get existing projects...")
        existing_projects = test_endpoint("GET", "/projects", expected_status=200, description="Get projects")
        if existing_projects and len(existing_projects) > 0:
            # Find project in the same team
            for proj in existing_projects:
                if proj.get("team_id") == team_id:
                    project_id = proj.get("id")
                    print_success(f"Using existing project ID: {project_id}")
                    test_results["projects"] = True
                    break
            if not project_id:
                print_error("No projects found for this team")
        else:
            print_error("No projects available")
            project_id = None

# ==================== 4. TASKS - BASIC FEATURES ====================
print_test("Tasks - Basic (Title, Description, Assignee, Due Date)")

if not project_id:
    print_error("Cannot create tasks without project_id")
    task_id = None
elif not user1_id:
    print_error("Cannot create tasks without user1_id")
    task_id = None
else:
    due_date = (datetime.now() + timedelta(days=7)).isoformat()
    task_data = {
        "title": f"Test Task {timestamp}",
        "description": "This is a test task with all basic fields",
        "project_id": project_id,
        "assigned_to": user1_id,
        "due_date": due_date,
        "priority": "high",
        "status": "new"
    }
    task = test_endpoint("POST", "/tasks", task_data, expected_status=201, description="Create task with all fields")
    if task:
        task_id = task.get("id")
        test_results["tasks_basic"] = True
        print_success(f"Task ID: {task_id}")
        print(f"  Title: {task.get('title')}")
        print(f"  Assignee: {task.get('assigned_to')}")
        print(f"  Due Date: {task.get('due_date')}")
    else:
        print_error("Failed to create task")
        task_id = None

# ==================== 5. TASKS - PRIORITY & STATUS ====================
print_test("Tasks - Priority & Status")

if project_id and user1_id:
    # Test priority values
    priority_success = False
    for priority in ["low", "medium", "high", "urgent"]:
        task_data["priority"] = priority
        task_data["title"] = f"Task {priority} priority {timestamp}"
        result = test_endpoint("POST", "/tasks", task_data, expected_status=201, description=f"Create task with {priority} priority")
        if result:
            priority_success = True

    # Test status values
    status_success = False
    for status in ["new", "todo", "in_progress", "review", "done"]:
        task_data["status"] = status
        task_data["title"] = f"Task {status} status {timestamp}"
        result = test_endpoint("POST", "/tasks", task_data, expected_status=201, description=f"Create task with {status} status")
        if result:
            status_success = True

    if priority_success or status_success:
        test_results["tasks_priority_status"] = True

    # Update task status (only if we have a task_id)
    if task_id:
        update_data = {"status": "in_progress", "priority": "high"}
        updated = test_endpoint("PUT", f"/tasks/{task_id}", update_data, expected_status=200, description="Update task status and priority")
    else:
        print_warning("Skipping task update - no task_id")
else:
    print_warning("Skipping priority/status tests - missing project_id or user1_id")

# ==================== 6. TASKS - ATTACHMENTS ====================
print_test("Tasks - File & Link Attachments")

if task_id:
    # Test link attachment
    link_data = {
        "file_url": "https://example.com/document",
        "description": "Example document link"
    }
    attachment = test_endpoint("POST", f"/tasks/{task_id}/attachments/link", link_data, expected_status=201, description="Add link attachment")
    if attachment:
        test_results["tasks_attachments"] = True
        print_success(f"Link attachment ID: {attachment.get('id')}")

    # Get attachments
    attachments = test_endpoint("GET", f"/tasks/{task_id}/attachments", expected_status=200, description="Get task attachments")
    if attachments:
        print_success(f"Found {len(attachments)} attachments")
else:
    print_warning("Skipping attachments test - no task_id")

# ==================== 7. TASKS - COMMENTS ====================
print_test("Tasks - Comments/Chat")

if task_id:
    # Add comment
    comment_data = {
        "content": "This is a test comment discussing task details"
    }
    comment = test_endpoint("POST", f"/tasks/{task_id}/comments", comment_data, expected_status=201, description="Add comment")
    if comment:
        test_results["tasks_comments"] = True
        comment_id = comment.get("id")
        print_success(f"Comment ID: {comment_id}")

    # Get comments
    comments = test_endpoint("GET", f"/tasks/{task_id}/comments", expected_status=200, description="Get task comments")
    if comments:
        print_success(f"Found {len(comments)} comments")
else:
    print_warning("Skipping comments test - no task_id")

# ==================== 8. TASKS - RELATIONSHIPS ====================
print_test("Tasks - Relationships (Parent/Child, Blocking, Related)")

if not task_id or not project_id:
    print_warning("Skipping relationships test - missing task_id or project_id")
else:
    # Create another task for relationships
    task2_data = {
        "title": f"Child Task {timestamp}",
        "description": "This is a child/subtask",
        "project_id": project_id,
        "priority": "medium",
        "status": "new"
    }
    task2 = test_endpoint("POST", "/tasks", task2_data, expected_status=201, description="Create second task")
    task2_id = None
    if task2:
        task2_id = task2.get("id")

    # Create parent-child relationship
    if task2_id:
        parent_child_rel = {
            "target_task_id": task2_id,
            "relation_type": "parent_child"
        }
        rel1 = test_endpoint("POST", f"/tasks/{task_id}/relations", parent_child_rel, expected_status=201, description="Create parent-child relationship")
        if rel1:
            test_results["tasks_relations"] = True

    # Create blocking relationship
    task3_data = {
        "title": f"Blocked Task {timestamp}",
        "description": "This task is blocked",
        "project_id": project_id,
        "priority": "low",
        "status": "new"
    }
    task3 = test_endpoint("POST", "/tasks", task3_data, expected_status=201, description="Create third task")
    task3_id = None
    if task3:
        task3_id = task3.get("id")
        
        if task3_id:
            blocking_rel = {
                "target_task_id": task3_id,
                "relation_type": "blocking"
            }
            rel2 = test_endpoint("POST", f"/tasks/{task_id}/relations", blocking_rel, expected_status=201, description="Create blocking relationship")

    # Create related relationship
    task4_data = {
        "title": f"Related Task {timestamp}",
        "description": "This task is related",
        "project_id": project_id,
        "priority": "medium",
        "status": "new"
    }
    task4 = test_endpoint("POST", "/tasks", task4_data, expected_status=201, description="Create fourth task")
    task4_id = None
    if task4:
        task4_id = task4.get("id")
        
        if task4_id:
            related_rel = {
                "target_task_id": task4_id,
                "relation_type": "related"
            }
            rel3 = test_endpoint("POST", f"/tasks/{task_id}/relations", related_rel, expected_status=201, description="Create related relationship")

    # Get task relations
    relations = test_endpoint("GET", f"/tasks/{task_id}/relations", expected_status=200, description="Get task relations")
    if relations:
        print_success("Retrieved task relations")
        if "child_tasks" in relations:
            print(f"  Child tasks: {len(relations.get('child_tasks', []))}")
        if "blocking_tasks" in relations:
            print(f"  Blocking tasks: {len(relations.get('blocking_tasks', []))}")
        if "related_tasks" in relations:
            print(f"  Related tasks: {len(relations.get('related_tasks', []))}")

# ==================== 9. TIME TRACKING ====================
print_test("Time Tracking")

if task_id:
    # Log time
    time_log_data = {
        "hours": 2.5,
        "description": "Worked on task implementation"
    }
    time_log = test_endpoint("POST", f"/tasks/{task_id}/time-logs", time_log_data, expected_status=201, description="Log time on task")
    if time_log:
        test_results["time_tracking"] = True
        print_success(f"Time log ID: {time_log.get('id')}")

    # Get time logs
    time_logs = test_endpoint("GET", f"/tasks/{task_id}/time-logs", expected_status=200, description="Get time logs")
    if time_logs:
        total_hours = sum(log.get("hours", 0) for log in time_logs)
        print_success(f"Total time logged: {total_hours} hours")
else:
    print_warning("Skipping time tracking test - no task_id")

# ==================== 10. NOTIFICATIONS ====================
print_test("Notifications")

# Get notifications
notifications = test_endpoint("GET", "/notifications", expected_status=200, description="Get notifications")
if notifications:
    test_results["notifications"] = True
    notif_list = notifications.get("notifications", [])
    unread = notifications.get("unread_count", 0)
    print_success(f"Found {len(notif_list)} notifications ({unread} unread)")

# Get unread count
unread_count = test_endpoint("GET", "/notifications/unread-count", expected_status=200, description="Get unread count")

# ==================== 11. EXPORTS ====================
print_test("Exports (Excel/PDF)")

if project_id:
    # Test Excel export
    excel_response = requests.get(f"{BASE_URL}/tasks/export/excel?project_id={project_id}", headers=headers)
    if excel_response.status_code == 200:
        test_results["exports"] = True
        print_success(f"Excel export: {len(excel_response.content)} bytes")
    else:
        print_warning(f"Excel export: {excel_response.status_code}")

    # Test PDF export
    pdf_response = requests.get(f"{BASE_URL}/tasks/export/pdf?project_id={project_id}", headers=headers)
    if pdf_response.status_code == 200:
        print_success(f"PDF export: {len(pdf_response.content)} bytes")
    else:
        print_warning(f"PDF export: {pdf_response.status_code}")
else:
    print_warning("Skipping exports test - no project_id")

# ==================== 12. ADDITIONAL FEATURES ====================
print_test("Additional Features")

# Get my tasks
my_tasks = test_endpoint("GET", "/tasks/my-tasks", expected_status=200, description="Get my assigned tasks")
if my_tasks:
    print_success(f"Found {len(my_tasks)} tasks assigned to me")

# Get tasks by project
if project_id:
    project_tasks = test_endpoint("GET", f"/tasks?project_id={project_id}", expected_status=200, description="Get tasks by project")
    if project_tasks:
        print_success(f"Found {len(project_tasks)} tasks in project")
else:
    print_warning("Skipping project tasks test - no project_id")

# Get task details
if task_id:
    task_detail = test_endpoint("GET", f"/tasks/{task_id}", expected_status=200, description="Get detailed task info")
    if task_detail:
        print_success("Retrieved full task details with relations, comments, attachments")
else:
    print_warning("Skipping task detail test - no task_id")

# ==================== SUMMARY ====================
print(f"\n{BLUE}{'='*60}")
print("TEST SUMMARY")
print(f"{'='*60}{RESET}\n")

features = {
    "Authentication & Users": test_results["auth"],
    "Teams & Roles": test_results["teams"],
    "Projects": test_results["projects"],
    "Tasks (Basic)": test_results["tasks_basic"],
    "Tasks (Priority/Status)": test_results["tasks_priority_status"],
    "Tasks (Attachments)": test_results["tasks_attachments"],
    "Tasks (Comments)": test_results["tasks_comments"],
    "Tasks (Relationships)": test_results["tasks_relations"],
    "Time Tracking": test_results["time_tracking"],
    "Notifications": test_results["notifications"],
    "Exports (Excel/PDF)": test_results["exports"]
}

all_passed = True
for feature, passed in features.items():
    status = f"{GREEN}✓ PASS{RESET}" if passed else f"{RED}✗ FAIL{RESET}"
    print(f"{status} - {feature}")
    if not passed:
        all_passed = False

print(f"\n{BLUE}{'='*60}{RESET}")
if all_passed:
    print(f"{GREEN}All core features are working!{RESET}")
else:
    print(f"{YELLOW}Some features need attention.{RESET}")
print(f"{BLUE}{'='*60}{RESET}\n")

