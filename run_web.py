#!/usr/bin/env python3
"""
Launch script for the Hindi Audio Processor Web Application
"""

import os
import sys
import subprocess
import logging
from pathlib import Path

# Add the project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def check_dependencies():
    """Check if all required dependencies are installed"""
    try:
        import fastapi
        import uvicorn
        import jinja2
        print("✅ Web dependencies are installed")
        return True
    except ImportError as e:
        print(f"❌ Missing web dependencies: {e}")
        print("📦 Installing web dependencies...")
        
        try:
            subprocess.check_call([
                sys.executable, "-m", "pip", "install", "-r", "requirements_web.txt"
            ])
            print("✅ Web dependencies installed successfully")
            return True
        except subprocess.CalledProcessError:
            print("❌ Failed to install web dependencies")
            return False

def main():
    """Main function to launch the web application"""
    print("🚀 Starting Hindi Audio Processor Web Application...")
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    # Change to the correct directory
    os.chdir(Path(__file__).parent)
    
    try:
        # Import and run the web app
        import uvicorn
        print("🌐 Starting web server at http://localhost:8000")
        print("📱 Open your browser and navigate to http://localhost:8000")
        print("⏹️  Press Ctrl+C to stop the server")
        
        uvicorn.run(
            "web_app:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
            log_level="info"
        )
        
    except KeyboardInterrupt:
        print("\n👋 Shutting down web server...")
    except Exception as e:
        print(f"❌ Error starting web server: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()