from opcua import ua, Server
import time
import random
from threading import Thread
from datetime import datetime

# -----------------------------
# Create OPC UA Server
# -----------------------------
server = Server()
server.set_endpoint("opc.tcp://10.10.10.64:4840/mixer/server")

uri = "http://mixer.opcua.server"
idx = server.register_namespace(uri)

objects = server.get_objects_node()

# -----------------------------
# Create Mixer Object
# -----------------------------
mixer = objects.add_object(idx, "Mixer_101")

signals = {
    "Speed": 1000,
    "Torque": 20,
    "Temperature": 60,
    "Current": 10,
    "Power": 5,
    "Volume": 100,
    "Vibration": 0.01
}

nodes = {}

for name, value in signals.items():
    node = mixer.add_variable(idx, name, value)
    node.set_writable()
    nodes[name] = node

# -----------------------------
# Pretty Print Function
# -----------------------------
def print_sensor_data(values: dict):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n📡 [{ts}] Mixer_101 Sensor Data")
    print("-" * 45)
    for k, v in values.items():
        print(f"{k:<15} : {v}")
    print("-" * 45)

# -----------------------------
# Value Update Thread
# -----------------------------
def update_values():
    while True:
        current_values = {
            "Speed": 1000 + random.randint(-50, 50),
            "Torque": round(20 + random.uniform(-2, 2), 2),
            "Temperature": round(60 + random.uniform(-1, 1), 2),
            "Current": round(10 + random.uniform(-1, 1), 2),
            "Power": round(5 + random.uniform(-0.5, 0.5), 2),
            "Volume": round(100 + random.uniform(-5, 5), 2),
            "Vibration": round(random.uniform(0.01, 0.05), 3)
        }

        # Update OPC UA nodes
        for key, value in current_values.items():
            nodes[key].set_value(value)

        # 👇 PRINT LIKE SENSOR OUTPUT
        print_sensor_data(current_values)

        time.sleep(1)

# -----------------------------
# Start Server
# -----------------------------
server.start()
print("✅ OPC UA Server started at opc.tcp://10.10.10.64:4840/mixer/server")

Thread(target=update_values, daemon=True).start()

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\n❌ Stopping server")
    server.stop()
