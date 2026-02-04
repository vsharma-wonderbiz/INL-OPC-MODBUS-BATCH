import time
import logging
from opcua import Client
from datetime import datetime, timezone

OPCUA_URL = "opc.tcp://10.10.10.93:4840"
PUBLISH_INTERVAL = 500  # ms


# ---------------- HANDLER ----------------
class DebugHandler:
    def datachange_notification(self, node, val, data):
        print("\n================ OPC UA DATA CHANGE ================")

        # ---- NODE ----
        print("Node object         :", node)
        print("NodeId              :", node.nodeid)
        print("NodeId (string)     :", node.nodeid.to_string())
        print("BrowseName          :", node.get_browse_name())
        print("DisplayName         :", node.get_display_name())

        # ---- DATA VALUE ----
        print("\n--- DataValue (val) ---")
        print("val                 :", val)
        print("val.Value           :", val.Value.Value)
        print("val.StatusCode      :", val.StatusCode)
        print("val.SourceTimestamp :", val.SourceTimestamp)
        print("val.ServerTimestamp :", val.ServerTimestamp)

        # ---- MONITORED ITEM ----
        print("\n--- MonitoredItemNotification (data) ---")
        print("data                :", data)
        print("ClientHandle        :", data.client_handle)
        print("MonitoredItemId     :", data.monitored_item_id)
        print("SamplingInterval    :", data.sampling_interval)
        print("QueueSize           :", data.queue_size)
        print("DiscardOldest       :", data.discard_oldest)
        print("Filter              :", data.filter)

        print("===================================================")


# ---------------- OPC NODE DISCOVERY ----------------
def get_child_by_name(parent, name):
    for child in parent.get_children():
        if child.get_browse_name().Name == name:
            return child
    return None


def get_all_mixers(res0_node):
    mixers = {}
    for child in res0_node.get_children():
        name = child.get_browse_name().Name
        if name.startswith("Mixer_"):
            mixers[name] = child
    return mixers


def discover_nodes(client):
    nodes = []

    root = client.get_objects_node()
    asrock = get_child_by_name(root, "ASRock")
    if not asrock:
        return nodes

    res0 = get_child_by_name(asrock, "RES0")
    if not res0:
        return nodes

    mixers = get_all_mixers(res0)

    for mixer_name, mixer_node in mixers.items():
        cathmi = get_child_by_name(mixer_node, "CATHMI")
        if not cathmi:
            continue

        for signal in cathmi.get_children():
            nodes.append(signal)

    return nodes


# ---------------- MAIN ----------------
def main():
    print("Connecting to OPC UA server...")
    client = Client(OPCUA_URL)
    client.connect()
    print("Connected ✅")

    print("Discovering nodes...")
    nodes = discover_nodes(client)
    print(f"Discovered {len(nodes)} nodes")

    if not nodes:
        print("No nodes found. Exiting.")
        return

    handler = DebugHandler()
    subscription = client.create_subscription(PUBLISH_INTERVAL, handler)
    print("Subscription created")

    for node in nodes:
        subscription.subscribe_data_change(node)
        print(f"Subscribed -> {node.nodeid}")

    print("\nListening for data changes... (Ctrl+C to stop)\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        client.disconnect()
        print("Disconnected")


if __name__ == "__main__":
    main()
