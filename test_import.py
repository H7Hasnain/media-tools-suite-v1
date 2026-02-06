
import sys
import os

# Mock environment variables
os.environ["APP_API_KEY"] = "123456"

print("Attempting to import app...")
try:
    import app
    print("Import successful!")
except Exception as e:
    print(f"Import failed: {e}")
    import traceback
    traceback.print_exc()
