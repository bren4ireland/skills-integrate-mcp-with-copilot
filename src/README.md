# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Sign up for activities

## Getting Started

1. Install the dependencies:

   ```
   pip install fastapi uvicorn
   ```

2. Run the application:

   ```
   python -m uvicorn src.app:app --reload
   ```

3. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## Teacher access

Only signed-in teachers can register or unregister students. Create an assigned
teacher password from the repository root before starting the application:

```
python -m src.teacher_credentials USERNAME
```

The command prompts for a password and stores a salted password hash in
`src/teachers.json`. This local file is ignored by Git; do not commit or share
it. Repeat the command to add a teacher or replace a password. Teachers can
sign in using the account icon; visitors can still view activities and rosters.
Sessions expire after eight hours or when the server restarts. This development
setup keeps sessions in one process and requires HTTPS for secure deployment.

## API Endpoints

| Method | Endpoint                                                          | Description                                                         |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Get all activities with their details and current participant count |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Sign up for an activity                                             |

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

All data is stored in memory, which means data will be reset when the server restarts.
