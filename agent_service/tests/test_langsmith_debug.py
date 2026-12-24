from dotenv import load_dotenv
from langsmith import Client
import os

load_dotenv(override=True)

print("Endpoint:", os.getenv("LANGSMITH_ENDPOINT"))

client = Client(
    api_url=os.environ["LANGSMITH_ENDPOINT"],
    api_key=os.environ["LANGSMITH_API_KEY"],
    workspace_id=os.environ["LANGSMITH_WORKSPACE_ID"],
)

try:
    projects = list(client.list_projects(limit=5))
    print("Successfully connected!")
    for project in projects:
        print(project.name)
except Exception as exc:
    print("Connection failed:", repr(exc))