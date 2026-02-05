#!/usr/bin/env python
"""
Main startup script for the OPC Server project.
Provides menu-driven access to all components.
"""

import os
import sys
import subprocess

def display_menu():
    """Display the main menu"""
    print("\n" + "="*60)
    print("OPC UA Mixer Data Monitoring System")
    print("="*60)
    print("\nSelect an option:")
    print("  1. Start OPC UA Server (reads Modbus data)")
    print("  2. Start OPC UA Client with PostgreSQL")
    print("  3. Start OPC UA Client with SQLite (MODSIM)")
    print("  4. Start OPC UA Client with SQLite (SIM2)")
    print("  5. Run Subscription Test")
    print("  6. Setup Security Credentials")
    print("  7. View Configuration")
    print("  8. Install Dependencies")
    print("  9. Exit")
    print("="*60)

def start_server():
    """Start the OPC UA Server"""
    print("\n[*] Starting OPC UA Server...")
    print("[*] The server reads from Modbus and exposes via OPC UA")
    try:
        subprocess.run([sys.executable, "OPC_SIM_SERVER.py"])
    except Exception as e:
        print(f"[!] Error starting server: {e}")

def start_postgres_client():
    """Start the OPC UA Client with PostgreSQL"""
    print("\n[*] Starting OPC UA Client (PostgreSQL)...")
    print("[*] This client subscribes to OPC UA nodes and logs to PostgreSQL")
    try:
        subprocess.run([sys.executable, "OPC_CLIENT_PUBSUB.PY"])
    except Exception as e:
        print(f"[!] Error starting client: {e}")

def start_sqlite_modsim_client():
    """Start the OPC UA Client with SQLite (MODSIM)"""
    print("\n[*] Starting OPC UA Client (SQLite - MODSIM)...")
    print("[*] This client discovers nodes and logs to SQLite")
    try:
        subprocess.run([sys.executable, "OPC_MODSIM_CLIENT.py"])
    except Exception as e:
        print(f"[!] Error starting client: {e}")

def start_sqlite_sim2_client():
    """Start the OPC UA Client with SQLite (SIM2)"""
    print("\n[*] Starting OPC UA Client (SQLite - SIM2)...")
    try:
        subprocess.run([sys.executable, "OPC_SIM_CLIENT2.py"])
    except Exception as e:
        print(f"[!] Error starting client: {e}")

def start_subscription_test():
    """Start the subscription test"""
    print("\n[*] Starting Subscription Test...")
    try:
        subprocess.run([sys.executable, "Subcription_object.py"])
    except Exception as e:
        print(f"[!] Error starting test: {e}")

def setup_security():
    """Setup security credentials"""
    print("\n[*] Setting up security credentials...")
    try:
        subprocess.run([sys.executable, "Security/OPC_SERVER_SECURITY.py"])
    except Exception as e:
        print(f"[!] Error setting up security: {e}")

def view_configuration():
    """View the current configuration"""
    print("\n[*] Current Configuration")
    print("="*60)
    
    # Check if .env exists
    if os.path.exists(".env"):
        print("\n[✓] .env file found. Configuration loaded from:")
        print("    - OPC_URL")
        print("    - MODBUS_HOST_IP")
        print("    - MODBUS_HOST_PORT")
        print("    - PG_HOST, PG_PORT, PG_DB")
        print("    - UPDATE_INTERVAL, PERIOD_INTERVAL")
        print("\n    To view/edit: Open .env file")
    else:
        print("\n[!] .env file not found!")
        print("[*] Please copy .env.template to .env and configure it:")
        print("    cp .env.template .env")
    
    # Check if nodes_config.json exists
    if os.path.exists("nodes_config.json"):
        print("\n[✓] nodes_config.json found with node definitions")
    else:
        print("\n[!] nodes_config.json not found!")
    
    # Check if credentials exist
    if os.path.exists("Security/credentials.json"):
        print("\n[✓] Security credentials configured")
    else:
        print("\n[!] Security credentials not configured")
        print("    Run option 6 to setup security")
    
    print("\n[*] Database Configuration:")
    print("    - SQLite: Mixer_data.db (auto-created)")
    print("    - PostgreSQL: Requires manual setup")

def install_dependencies():
    """Install Python dependencies"""
    print("\n[*] Installing Python dependencies...")
    print("[*] This may take a few minutes...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("\n[✓] Dependencies installed successfully!")
    except Exception as e:
        print(f"[!] Error installing dependencies: {e}")

def main():
    """Main menu loop"""
    while True:
        display_menu()
        choice = input("\nEnter your choice (1-9): ").strip()
        
        if choice == "1":
            start_server()
        elif choice == "2":
            start_postgres_client()
        elif choice == "3":
            start_sqlite_modsim_client()
        elif choice == "4":
            start_sqlite_sim2_client()
        elif choice == "5":
            start_subscription_test()
        elif choice == "6":
            setup_security()
        elif choice == "7":
            view_configuration()
        elif choice == "8":
            install_dependencies()
        elif choice == "9":
            print("\n[*] Exiting... Goodbye!")
            break
        else:
            print("\n[!] Invalid choice. Please try again.")
        
        input("\nPress Enter to continue...")

if __name__ == "__main__":
    main()
