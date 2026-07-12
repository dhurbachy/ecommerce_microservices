import subprocess
import sys
import time

def run_services():
    print("Starting Microservices...")
    product_proc=subprocess.Popen([sys.executable,"product_service/app/main.py"])
    order_proc=subprocess.Popen([sys.executable,"order_service/app/main.py"])
    try:
       while True:
          time.sleep(1)
    except KeyboardInterrupt:
       print("\n Shutting down services gracefully...")
       product_proc.terminate()
       order_proc.terminate()
       print("All Services Stopped")
    

if __name__=="__main__":
  run_services()