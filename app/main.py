import os
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Form
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
import redis.asyncio as redis

# Initialize Redis connection via environment variable
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6380")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Create Redis pool
    app.state.redis = redis.from_url(REDIS_URL, decode_responses=True)
    yield
    # Shutdown: Close connections
    await app.state.redis.close()

app = FastAPI(lifespan=lifespan)
templates = Jinja2Templates(directory="app/templates")

@app.get("/")
async def index(request: Request):
    r = request.app.state.redis
    # Fetch all keys matching the todo pattern
    keys = await r.keys("todo:*")
    todos = []
    for key in keys:
        todo = await r.hgetall(key)
        todo['id'] = key.split(":")[1]
        todos.append(todo)

    return templates.TemplateResponse("index.html", {"request": request, "todos": todos})
@app.post("/add")
async def add_todo(title: str = Form(...)):
    r = app.state.redis
    todo_id = str(uuid.uuid4())
    # Store as a Redis Hash
    await r.hset(f"todo:{todo_id}", mapping={"title": title, "completed": "False"})
    return RedirectResponse(url="/", status_code=303)

@app.post("/delete/{todo_id}")
async def delete_todo(todo_id: str):
    await app.state.redis.delete(f"todo:{todo_id}")
    return RedirectResponse(url="/", status_code=303)

@app.post("/toggle/{todo_id}")
async def toggle_todo(todo_id: str):
    r = app.state.redis
    current = await r.hget(f"todo:{todo_id}", "completed")
    new_status = "True" if current == "False" else "False"
    await r.hset(f"todo:{todo_id}", "completed", new_status)
    return RedirectResponse(url="/", status_code=303)