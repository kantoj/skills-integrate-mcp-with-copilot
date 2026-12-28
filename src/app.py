"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

import hashlib
import hmac
import os
import time
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")

TEACHER_SESSION_DURATION_SECONDS = 8 * 60 * 60


class TeacherLogin(BaseModel):
    username: str
    password: str


def get_teacher_auth_settings():
    username = os.getenv("TEACHER_USERNAME")
    password = os.getenv("TEACHER_PASSWORD")
    session_secret = os.getenv("TEACHER_SESSION_SECRET")
    if not username or not password or not session_secret:
        return None
    if len(session_secret.encode("utf-8")) < 32:
        raise HTTPException(
            status_code=503,
            detail="Teacher session secret must be at least 32 bytes"
        )
    return username, password, session_secret


def create_teacher_session_token(session_secret: str) -> str:
    expires_at = str(int(time.time()) + TEACHER_SESSION_DURATION_SECONDS)
    signature = hmac.new(
        session_secret.encode("utf-8"),
        expires_at.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return f"{expires_at}.{signature}"


def require_teacher(authorization: str | None = Header(default=None)):
    settings = get_teacher_auth_settings()
    if settings is None:
        raise HTTPException(
            status_code=503,
            detail="Teacher authentication is not configured"
        )

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Teacher login required")

    try:
        expires_at, signature = authorization[7:].split(".", maxsplit=1)
        expiration_time = int(expires_at)
    except ValueError as error:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired teacher session"
        ) from error

    expected_signature = hmac.new(
        settings[2].encode("utf-8"),
        expires_at.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    if (
        expiration_time <= int(time.time())
        or not hmac.compare_digest(signature, expected_signature)
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired teacher session"
        )


# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=os.path.join(Path(__file__).parent,
          "static")), name="static")

# In-memory activity database
activities = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.post("/auth/login")
def login(teacher: TeacherLogin):
    settings = get_teacher_auth_settings()
    if settings is None:
        raise HTTPException(
            status_code=503,
            detail="Teacher authentication is not configured"
        )

    username_matches = hmac.compare_digest(
        teacher.username.encode("utf-8"),
        settings[0].encode("utf-8")
    )
    password_matches = hmac.compare_digest(
        teacher.password.encode("utf-8"),
        settings[1].encode("utf-8")
    )
    if not (username_matches and password_matches):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    return {
        "access_token": create_teacher_session_token(settings[2]),
        "token_type": "bearer",
        "expires_in": TEACHER_SESSION_DURATION_SECONDS
    }


@app.get("/activities")
def get_activities():
    return activities


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(
    activity_name: str,
    email: str,
    _: None = Depends(require_teacher)
):
    """Sign up a student for an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is not already signed up
    if email in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is already signed up"
        )

    # Add student
    activity["participants"].append(email)
    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(
    activity_name: str,
    email: str,
    _: None = Depends(require_teacher)
):
    """Unregister a student from an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is signed up
    if email not in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is not signed up for this activity"
        )

    # Remove student
    activity["participants"].remove(email)
    return {"message": f"Unregistered {email} from {activity_name}"}
