import os


os.environ["APP_ENV"] = "test"
os.environ["AUTH_MODE"] = "demo"
os.environ["DATABASE_URL"] = ""
os.environ["HF_INFERENCE_PATH"] = "/v1/chat/completions"
