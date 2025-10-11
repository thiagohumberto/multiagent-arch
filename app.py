from flask import Flask
from flask_cors import CORS
from dotenv import load_dotenv
import os
from google.adk.sessions import InMemorySessionService

from routes.page_routes import register_page_routes

load_dotenv()
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "False"

app = Flask(__name__)
CORS(app)

APP_NAME = "news_analyzer_pipeline_api"
session_service = InMemorySessionService()

register_page_routes(app, APP_NAME, session_service)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)