import subprocess
import sys
import time
import os

def start_processes():
    print("Starting Auto-Documenter Full-Stack Application...")
    
    processes = []
    
    # 1. Start FastAPI Backend (Port 8000)
    print("Starting Backend API (FastAPI) on port 8000...")
    backend_env = os.environ.copy()
    backend_process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--reload", "--port", "8000"],
        cwd=os.path.join(os.getcwd(), "backend"),
        env=backend_env,
        shell=False
    )
    processes.append(("Backend", backend_process))
    
    # 2. Start MkDocs Site (Port 8001 to avoid conflict with backend)
    print("Starting Documentation Site (MkDocs) on port 8001...")
    mkdocs_process = subprocess.Popen(
        [sys.executable, "-m", "mkdocs", "serve", "-a", "127.0.0.1:8001"],
        cwd=os.getcwd(),
        shell=True if sys.platform == "win32" else False
    )
    processes.append(("MkDocs", mkdocs_process))
    
    # 3. Start Next.js Frontend (Port 3000)
    print("Starting Frontend Dashboard (Next.js) on port 3000...")
    frontend_process = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=os.path.join(os.getcwd(), "frontend"),
        shell=True
    )
    processes.append(("Frontend", frontend_process))
    
    print("\nAll services started successfully!")
    print("--------------------------------------------------")
    print("* Frontend Dashboard:  http://localhost:3000")
    print("* Backend API Docs:    http://localhost:8000/docs")
    print("* Generated Docs:      http://127.0.0.1:8001")
    print("--------------------------------------------------")
    print("Press Ctrl+C to stop all services.\n")
    
    try:
        # Keep main thread alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down all services...")
        for name, p in processes:
            print(f"Terminating {name}...")
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
        print("Goodbye!")

if __name__ == "__main__":
    start_processes()

