# API Testing Guide

This guide helps you test all the required functionality of the Team Work API.

## Prerequisites

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Start the server:**
   ```bash
   uvicorn main:app --reload
   ```
   The API will be available at `http://localhost:8000`

3. **Access Swagger UI:**
   Open `http://localhost:8000/docs` in your browser to see all available endpoints.

## Running Tests

### Option 1: Python Test Script (Recommended)

```bash
# Install requests if not already installed
pip install requests

# Run the comprehensive test
python test_api_functionality.py
```

### Option 2: Bash/Curl Test Script

```bash
# Make sure curl is installed
chmod +x test_api_curl.sh
./test_api_curl.sh
```

### Option 3: Manual Testing with Swagger UI

1. Open `http://localhost:8000/docs`
2. Click "Authorize" and login to get a token
3. Test endpoints directly in the Swagger interface

## Test Coverage

The test scripts verify the following functionality:

### ✅ 1. Tasks
- [x] Create task with title, description, assignee, due date
- [x] Set task priority (low, medium, high, urgent)
- [x] Set task status (new, todo, in_progress, review, done)
- [x] Attach files and links to tasks
- [x] Add comments/chat to tasks
- [x] Task relationships:
  - [x] Parent-child tasks (subtasks)
  - [x] Blocking tasks (dependencies)
  - [x] Related tasks

### ✅ 2. Deadlines and Planning
- [x] Set due dates for tasks
- [x] Set dependencies between tasks (blocking relationships)
- [x] Notifications for approaching deadlines (via notification system)

### ✅ 3. Time Tracking
- [x] Log time spent on tasks
- [x] View time logs per task
- [x] Total time calculation

### ✅ 4. Analytics and Reports
- [x] Export tasks to Excel
- [x] Export tasks to PDF
- [x] Get task statistics (via task endpoints)

### ✅ 5. Users and Collaboration
- [x] User registration and authentication
- [x] Teams with roles (admin, manager, member)
- [x] Notifications for comments, updates, deadlines
- [x] Assign tasks to team members

## Key Endpoints Tested

### Authentication
- `POST /api/v1/users` - Register user
- `POST /api/v1/auth/login` - Login and get token
- `GET /api/v1/users/me` - Get current user

### Teams
- `POST /api/v1/teams` - Create team
- `GET /api/v1/teams/{id}/members` - Get team members
- `PATCH /api/v1/teams/{id}/members/{user_id}/role` - Update member role

### Projects
- `POST /api/v1/projects` - Create project
- `GET /api/v1/projects` - List projects

### Tasks
- `POST /api/v1/tasks` - Create task
- `GET /api/v1/tasks/{id}` - Get task details
- `PUT /api/v1/tasks/{id}` - Update task
- `GET /api/v1/tasks/my-tasks` - Get my assigned tasks
- `GET /api/v1/tasks?project_id={id}` - Get tasks by project

### Task Attachments
- `POST /api/v1/tasks/{id}/attachments/link` - Add link attachment
- `POST /api/v1/tasks/{id}/attachments/file` - Upload file attachment
- `GET /api/v1/tasks/{id}/attachments` - Get attachments

### Task Comments
- `POST /api/v1/tasks/{id}/comments` - Add comment
- `GET /api/v1/tasks/{id}/comments` - Get comments

### Task Relationships
- `POST /api/v1/tasks/{id}/relations` - Create relationship
- `GET /api/v1/tasks/{id}/relations` - Get relationships
- `GET /api/v1/tasks/{id}/subtasks` - Get subtasks

### Time Tracking
- `POST /api/v1/tasks/{id}/time-logs` - Log time
- `GET /api/v1/tasks/{id}/time-logs` - Get time logs

### Notifications
- `GET /api/v1/notifications` - Get notifications
- `GET /api/v1/notifications/unread-count` - Get unread count

### Exports
- `GET /api/v1/tasks/export/excel` - Export to Excel
- `GET /api/v1/tasks/export/pdf` - Export to PDF

## Expected Test Results

When running the test scripts, you should see:

```
=== Testing: Authentication & User Management ===
✓ Register User 1 (Status: 201)
✓ Login User 1 (Status: 200)
✓ Get current user (Status: 200)

=== Testing: Teams & Roles ===
✓ Create team (Status: 201)
✓ Get team members (Status: 200)

=== Testing: Projects ===
✓ Create project (Status: 201)

=== Testing: Tasks - Basic ===
✓ Create task with all fields (Status: 201)

... and so on
```

## Troubleshooting

### Server not running
```bash
# Start the server
uvicorn main:app --reload
```

### Database errors
```bash
# The database is created automatically on first run
# If you need to reset it, delete teamwork.db
rm teamwork.db
# Then restart the server
```

### Authentication errors
- Make sure you're using the correct token format: `Bearer <token>`
- Tokens expire after 30 minutes by default
- Re-login to get a new token

### Missing endpoints
- Check `main.py` to see which routers are included
- Verify the endpoint exists in the router file
- Check Swagger UI at `/docs` for all available endpoints

## Notes

- The test scripts create test data that persists in the database
- You may want to clean up test data after testing
- Some features like Gantt charts and @mentions may require frontend implementation
- Workload charts and efficiency analysis can be built using the existing endpoints

