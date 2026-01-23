# Team Work API

A comprehensive team collaboration and task management REST API built with FastAPI, SQLAlchemy, and JWT authentication.

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104.1-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## 🚀 Features

### 👥 User Management
- User registration with email validation
- Secure password hashing with bcrypt
- JWT-based authentication
- User profile management

### 🏢 Team Collaboration
- Create and manage teams
- Join teams with unique codes
- View team members
- Team-based access control

### 📁 Project Management
- Create projects within teams
- Team-based project access
- Project listing with pagination

### ✅ Task Management
- **Full CRUD operations** for tasks
- Task assignment and reassignment
- Priority levels (Low, Medium, High, Urgent)
- Status tracking (Todo, In Progress, Review, Done)
- Due date management
- **Filtering & Search** by project, status, priority, assignee

### 💬 Task Comments
- Add comments/chat messages to tasks
- Edit and delete comments
- Comment threading support

### 📎 Attachments
- File upload attachments
- URL/link attachments
- Attachment descriptions

### 🔗 Task Relations
- **Parent-Child** relationships (subtasks)
- **Blocking** dependencies
- **Related** tasks linking
- Circular dependency detection

### ⏱️ Time Logging
- Log time spent on tasks
- Track work hours with descriptions
- Time log history per task

### 🔔 Notifications
- Automatic notifications for task updates
- Assignment notifications
- Unread count tracking
- Mark as read/delete notifications

### 📊 Export Capabilities
- **Excel export** with pandas + openpyxl
- **PDF export** with ReportLab
- Filtered exports by project/status

## 🛠️ Tech Stack

| Component | Technology |
|-----------|------------|
| Framework | FastAPI 0.104.1 |
| Database | SQLite (SQLAlchemy 2.0) |
| Authentication | JWT (python-jose) |
| Password Hashing | passlib + bcrypt |
| Validation | Pydantic v2 |
| Migrations | Alembic |
| Excel Export | pandas + openpyxl |
| PDF Export | ReportLab |

## 📋 Prerequisites

- Python 3.10+
- pip

## ⚡ Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/team_work_api.git
cd team_work_api
```

### 2. Create virtual environment

```bash
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# or
.venv\Scripts\activate     # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the server

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 5. Access the API

- **API Base URL:** http://localhost:8000
- **Swagger UI:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/health

## 📚 API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/login` | Login and get JWT token |

### Users
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/users/` | Register new user |
| GET | `/api/v1/users/me` | Get current user profile |

### Teams
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/teams/` | Create a new team |
| GET | `/api/v1/teams/` | Get all teams |
| GET | `/api/v1/teams/my-teams` | Get user's teams |
| GET | `/api/v1/teams/{id}` | Get team by ID |
| POST | `/api/v1/teams/join` | Join a team |
| GET | `/api/v1/teams/{id}/members` | Get team members |

### Projects
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/projects/` | Create a project |
| GET | `/api/v1/projects/` | Get all accessible projects |
| GET | `/api/v1/projects/{id}` | Get project by ID |

### Tasks
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/tasks/` | Create a task |
| GET | `/api/v1/tasks/` | Get all tasks (with filters) |
| GET | `/api/v1/tasks/my-tasks` | Get tasks assigned to me |
| GET | `/api/v1/tasks/created-by-me` | Get tasks I created |
| GET | `/api/v1/tasks/{id}` | Get task details |
| PUT | `/api/v1/tasks/{id}` | Update a task |
| DELETE | `/api/v1/tasks/{id}` | Delete a task |

### Task Comments
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/tasks/{id}/comments` | Add comment |
| GET | `/api/v1/tasks/{id}/comments` | Get comments |
| PUT | `/api/v1/tasks/comments/{id}` | Update comment |
| DELETE | `/api/v1/tasks/comments/{id}` | Delete comment |

### Task Attachments
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/tasks/{id}/attachments/upload` | Upload file |
| POST | `/api/v1/tasks/{id}/attachments/link` | Add link |
| GET | `/api/v1/tasks/{id}/attachments` | Get attachments |
| DELETE | `/api/v1/tasks/attachments/{id}` | Delete attachment |

### Task Relations
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/tasks/{id}/relations` | Create relation |
| GET | `/api/v1/tasks/{id}/relations` | Get all relations |
| DELETE | `/api/v1/tasks/{id}/relations/{target_id}` | Delete relation |
| GET | `/api/v1/tasks/{id}/subtasks` | Get subtasks |
| GET | `/api/v1/tasks/{id}/blocked-tasks` | Get blocked tasks |
| GET | `/api/v1/tasks/{id}/dependencies` | Get dependencies |

### Time Logs
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/tasks/{id}/time-logs` | Log time |
| GET | `/api/v1/tasks/{id}/time-logs` | Get time logs |
| DELETE | `/api/v1/tasks/time-logs/{id}` | Delete time log |

### Export
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/tasks/export/excel` | Export to Excel |
| GET | `/api/v1/tasks/export/pdf` | Export to PDF |

### Notifications
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/notifications/` | Get notifications |
| GET | `/api/v1/notifications/unread-count` | Get unread count |
| PATCH | `/api/v1/notifications/{id}/read` | Mark as read |
| DELETE | `/api/v1/notifications/{id}` | Delete notification |
| DELETE | `/api/v1/notifications/` | Clear all |

### Statistics
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/tasks/member/{user_id}/task-count` | Get member task count |

## 🔐 Authentication

The API uses JWT Bearer token authentication. Include the token in the Authorization header:

```bash
Authorization: Bearer <your_jwt_token>
```

### Example Login Request

```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "yourpassword"}'
```

### Example Authenticated Request

```bash
curl -X GET "http://localhost:8000/api/v1/users/me" \
  -H "Authorization: Bearer <your_jwt_token>"
```

## 📁 Project Structure

```
team_work_api/
├── app/
│   ├── core/
│   │   ├── config.py        # App settings
│   │   ├── database.py      # DB connection
│   │   ├── dependencies.py  # Auth dependencies
│   │   └── security.py      # JWT & password utils
│   ├── models/
│   │   ├── user.py          # User model
│   │   ├── team.py          # Team & TeamMember models
│   │   ├── project.py       # Project model
│   │   ├── task.py          # Task & related models
│   │   ├── notification.py  # Notification model
│   │   └── timelog.py       # TimeLog model
│   ├── routers/
│   │   ├── auth.py          # Auth endpoints
│   │   ├── users.py         # User endpoints
│   │   ├── teams.py         # Team endpoints
│   │   ├── projects.py      # Project endpoints
│   │   ├── tasks.py         # Task endpoints
│   │   └── notifications.py # Notification endpoints
│   └── schemas/
│       └── ...              # Pydantic schemas
├── static/
│   └── swagger-ui/          # Local Swagger UI files
├── uploads/
│   └── task_attachments/    # Uploaded files
├── main.py                  # App entry point
├── requirements.txt         # Dependencies
└── teamwork.db              # SQLite database
```

## ⚙️ Configuration

Environment variables can be set to configure the application:

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | `your-secret-key...` | JWT signing key |
| `DATABASE_URL` | `sqlite:///./teamwork.db` | Database connection |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Token expiration |

> ⚠️ **Important:** Change the `SECRET_KEY` in production!

## 📝 License

This project is licensed under the MIT License.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

**Built with ❤️ using FastAPI**
