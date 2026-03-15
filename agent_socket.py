"""
Network Agent — Socket Telnet Version
Uses raw sockets instead of telnetlib (removed in Python 3.13).
"""

import os
import re
import time
import socket
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langgraph.prebuilt import create_react_agent
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

# ─────────────────────────────────────────────
# Raw socket telnet helpers
# ─────────────────────────────────────────────

def telnet_cmd(command: str, wait: float = 3.0) -> str:
    host = os.environ.get("DEVICE_HOST", "127.0.0.1")
    port = int(os.environ.get("DEVICE_PORT", "5016"))
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(30)
        s.connect((host, port))
        time.sleep(1.5)

        # Read initial banner/prompt
        try:
            s.recv(4096)
        except Exception:
            pass

        # Send enter to get prompt
        s.sendall(b"\r\n")
        time.sleep(1)
        try:
            s.recv(4096)
        except Exception:
            pass

        # Send command
        s.sendall(command.encode("ascii") + b"\r\n")
        time.sleep(wait)

        # Read response
        output = b""
        s.settimeout(2)
        while True:
            try:
                chunk = s.recv(4096)
                if not chunk:
                    break
                output += chunk
                time.sleep(0.3)
            except socket.timeout:
                break

        s.close()
        # Strip telnet control characters
        result = output.decode("ascii", errors="ignore")
        result = re.sub(r'\xff[\xfb-\xfe].', '', result)  # strip telnet negotiation
        return result.strip()
    except Exception as e:
        return f"Error: {str(e)}"


def telnet_config(commands: list, wait: float = 1.5) -> str:
    host = os.environ.get("DEVICE_HOST", "127.0.0.1")
    port = int(os.environ.get("DEVICE_PORT", "5016"))
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(30)
        s.connect((host, port))
        time.sleep(1.5)

        try:
            s.recv(4096)
        except Exception:
            pass

        s.sendall(b"\r\n")
        time.sleep(1)
        try:
            s.recv(4096)
        except Exception:
            pass

        # Enter config mode
        s.sendall(b"conf t\r\n")
        time.sleep(wait)
        try:
            s.recv(4096)
        except Exception:
            pass

        # Send each command
        for cmd in commands:
            s.sendall(cmd.encode("ascii") + b"\r\n")
            time.sleep(wait)

        # Exit and save
        s.sendall(b"end\r\n")
        time.sleep(wait)
        s.sendall(b"write memory\r\n")
        time.sleep(2)

        output = b""
        s.settimeout(2)
        while True:
            try:
                chunk = s.recv(4096)
                if not chunk:
                    break
                output += chunk
                time.sleep(0.3)
            except socket.timeout:
                break

        s.close()
        result = output.decode("ascii", errors="ignore")
        result = re.sub(r'\xff[\xfb-\xfe].', '', result)
        return result.strip()
    except Exception as e:
        return f"Error: {str(e)}"


# ─────────────────────────────────────────────
# Quick connection test
# ─────────────────────────────────────────────

def test_connection():
    print("Testing connection to router...")
    result = telnet_cmd("show version", wait=4)
    if "Error" in result:
        print(f"❌ Failed: {result}")
    else:
        print("✅ Connected!")
        print(result[:200])


# ─────────────────────────────────────────────
# TOOLS
# ─────────────────────────────────────────────

@tool
def get_device_info() -> str:
    """
    Get basic information about the Cisco IOS router: hostname, IOS version,
    uptime, model, and memory. Use this to identify the device.
    """
    return telnet_cmd("show version", wait=4)


@tool
def get_interfaces() -> str:
    """
    List all interfaces on the Cisco router with IP addresses and up/down status.
    Use this to see what interfaces exist and their current state.
    """
    return telnet_cmd("show ip interface brief", wait=3)


@tool
def get_routes() -> str:
    """
    Show the full IP routing table including connected, static, and dynamic routes.
    Use this to understand how traffic is being routed on the device.
    """
    return telnet_cmd("show ip route", wait=3)


@tool
def get_arp_table() -> str:
    """
    Show the ARP table — IP to MAC address mappings for directly connected hosts.
    Use this to see which hosts are reachable on each interface.
    """
    return telnet_cmd("show arp", wait=3)


@tool
def get_running_config() -> str:
    """
    Retrieve the full running configuration of the Cisco router.
    Use this to see all current settings including interfaces, routing, and ACLs.
    """
    return telnet_cmd("show running-config", wait=6)


@tool
def configure_interface(interface: str, ip_address: str, subnet_mask: str, description: str = "") -> str:
    """
    Configure an IP address on a Cisco router interface and bring it up with no shutdown.
    Use this to assign or change IP addresses on router interfaces.
    Args:
        interface: Interface name e.g. FastEthernet0/0 or GigabitEthernet1/0
        ip_address: IP address to assign e.g. 192.168.1.1
        subnet_mask: Subnet mask e.g. 255.255.255.0
        description: Optional interface description
    """
    if not re.match(r"^[A-Za-z]+[\d/\.]+$", interface):
        return "Error: Invalid interface name."
    if not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", ip_address):
        return "Error: Invalid IP address format."
    if not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", subnet_mask):
        return "Error: Invalid subnet mask format."

    commands = [
        f"interface {interface}",
        f"ip address {ip_address} {subnet_mask}",
        "no shutdown"
    ]
    if description:
        commands.insert(1, f"description {description}")

    result = telnet_config(commands)
    verify = telnet_cmd(f"show interface {interface}", wait=3)
    return f"✅ Configured {interface} with {ip_address} {subnet_mask}\n\nOutput:\n{result}\n\nVerification:\n{verify}"


@tool
def set_hostname(hostname: str) -> str:
    """
    Change the hostname of the Cisco router.
    Use this to rename the router for identification purposes.
    Args:
        hostname: New hostname using only letters, numbers, and hyphens (max 63 chars)
    """
    if not re.match(r"^[A-Za-z0-9\-]{1,63}$", hostname):
        return "Error: Invalid hostname. Use only letters, numbers, and hyphens."

    result = telnet_config([f"hostname {hostname}"])
    return f"✅ Hostname changed to '{hostname}'\n{result}"


# ─────────────────────────────────────────────
# AGENT
# ─────────────────────────────────────────────

SYSTEM_PROMPT = """You are NetBot, an expert network engineer AI assistant.
You manage a Cisco IOS router through direct tool calls.

Your behavior:
- Always use tools to get real data — never guess or make up output
- Read device state BEFORE making any changes
- After every configuration change, verify it was applied
- Explain what you are doing before each tool call
- Report errors clearly with suggested fixes
"""


def run():
    print("\n🌐 NetBot — Network Engineer AI Agent")
    print("   Powered by Claude + LangChain + Socket Telnet")
    print("   Type 'quit' to exit.\n")

    # Test connection first
    test_connection()
    print()

    tools = [
        get_device_info,
        get_interfaces,
        get_routes,
        get_arp_table,
        get_running_config,
        configure_interface,
        set_hostname,
    ]

    llm = ChatAnthropic(
        model="claude-sonnet-4-6",
        temperature=0,
        api_key=os.getenv("ANTHROPIC_API_KEY"),
    )

    agent = create_react_agent(llm, tools)
    history = []

    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nNetBot: Goodbye! 👋")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "bye"):
            print("NetBot: Goodbye! 👋")
            break

        history.append(HumanMessage(content=user_input))

        try:
            result = agent.invoke({
                "messages": [SystemMessage(content=SYSTEM_PROMPT)] + history
            })
            last = result["messages"][-1]
            text = last.content
            if isinstance(text, list):
                text = " ".join(b.get("text", "") for b in text if isinstance(b, dict) and b.get("type") == "text")
            print(f"\nNetBot: {text}\n")
            history.append(last)
        except Exception as e:
            print(f"\nNetBot: Something went wrong — {str(e)}\n")


if __name__ == "__main__":
    run()
