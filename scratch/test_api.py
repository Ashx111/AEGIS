import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

print("Current Working Directory:", os.getcwd())
env_path = os.path.join(os.getcwd(), ".env")
print("Expected .env path:", env_path)
print(".env file exists:", os.path.exists(env_path))

if os.path.exists(env_path):
    with open(env_path, "r") as f:
        print("Raw .env content first line:", f.readline().strip())

# Explicitly load
load_dotenv(dotenv_path=env_path)
api_key = os.getenv("GOOGLE_API_KEY")
print(f"API Key found (length): {len(api_key) if api_key else 0}")
print(f"API Key prefix: {api_key[:10] if api_key else 'None'}")

if api_key:
    # Remove quotes if they were kept
    if api_key.startswith('"') and api_key.endswith('"'):
        api_key = api_key[1:-1]
        print(f"Cleaned API Key (length): {len(api_key)}")

try:
    print("Testing gemini-2.5-flash...")
    llm = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        api_key=api_key,
        temperature=0.1
    )
    res = llm.invoke("Hello, answer with 'API works!' if you receive this.")
    print("Response:", res.content)
except Exception as e:
    print("gemini-2.5-flash error:", e)
