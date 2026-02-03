from opcua import Client
import time
from datetime import datetime

# -----------------------------------
# Data Change Handler
# -----------------------------------
class SubHandler:
    def datachange_notification(self, node, val, data):
        ts = datetime.now().strftime("%H:%M:%S")
        browse_name = node.get_browse_name().Name
        print(f"[{ts}] {browse_name:<12} -> {val}")

# -----------------------------------
# Connect to Server
# -----------------------------------
client = Client("opc.tcp://10.10.10.64:4840/mixer/server")
client.connect()
print("✅ Connected to OPC UA Server")

# -----------------------------------
# Browse Address Space (IMPORTANT)
# -----------------------------------
objects = client.get_objects_node()

# Get Mixer_101 object safely
mixer = objects.get_child(["2:Mixer_101"])
print("📦 Found object:", mixer)

# Get all signal nodes under Mixer_101
signal_nodes = mixer.get_children()

print("📡 Signals found:")
for n in signal_nodes:
    print("  -", n.get_browse_name().Name)

# -----------------------------------
# Create Subscription (slow publishing)
# -----------------------------------
handler = SubHandler()

subscription = client.create_subscription(
    2000,   # 👈 publish every 2 seconds (slow client)
    handler
)

# -----------------------------------
# Subscribe with QUEUE (CORE PART)
# -----------------------------------
handles = []
for node in signal_nodes:
    handle = subscription.subscribe_data_change(
        node,
        queuesize=5   # 👈 SERVER-SIDE INTERNAL QUEUE
    )
    handles.append(handle)

print("✅ Subscribed with queueSize=5")

# -----------------------------------
# Run Client
# -----------------------------------
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\n❌ Disconnecting client")
    subscription.delete()
    client.disconnect()
