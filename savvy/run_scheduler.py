import time
import subprocess
import sys
from datetime import datetime

def run_job():
    print(f"[{datetime.now()}] Checking for new emails...")
    # Run the django management command
    result = subprocess.run([sys.executable, 'manage.py', 'process_emails'], capture_output=True, text=True)
    
    if result.returncode == 0:
        print(result.stdout)
    else:
        print("Error:", result.stderr)

if __name__ == "__main__":
    print("Starting Email Processor Scheduler...")
    print("Press Ctrl+C to stop.")
    
    try:
        while True:
            run_job()
            # Wait for 60 seconds (or 1 minute) before next check
            time.sleep(60) 
    except KeyboardInterrupt:
        print("\nScheduler stopped.")
