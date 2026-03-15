"""
Network MCP Server
Connects to a Cisco IOS router via console (telnet) and exposes tools
for an AI agent to read and configure the device.
"""

import os
import re
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException

load_dotenv()

# ─────────────────────────────────────────────
# MCP Server
# ─────────────────────────────────────────────

mcp = FastMCP("network-tools")

# ─────────────────────────────────────────────
# Helper: connect to device
# ─────────────────────────────────────────────

def get_connection():
    """Create and return a Netmiko connection to the router."""
    device = {
        "device_type": "cisco_ios_telnet",
        "host": os.environ.get("DEVICE_HOST", "127.0.0.1"),
        "port": int(os.environ.get("DEVICE_PORT", "5016")),
        "username": "",
        "password": "",
        "secret": "",
        "global_delay_factor": 5,
        "timeout": 120,
        "read_timeout_override": 120,
        "fast_cli": False,
        "blocking_timeout": 120,
    }
    return ConnectHandler(**device)


# ─────────────────────────────────────────────
# TOOL 1: get_device_info
# ─────────────────────────────────────────────

@mcp.tool()
def get_device_info() -> str:
    """
    Get basic information about the network device including hostname,
    IOS version, uptime, model, and serial number.
    Use this to identify the device and confirm connectivity.
    """
    try:
        with get_connection() as conn:
            output = conn.send_command("show version", read_timeout=30)
            return f"Device Info:\n{output}"
    except NetmikoTimeoutException:
        return "Error: Connection timed out. Is the router running in GNS3?"
    except Exception as e:
        return f"Error connecting to device: {str(e)}"


# ─────────────────────────────────────────────
# TOOL 2: get_interfaces
# ─────────────────────────────────────────────

@mcp.tool()
def get_interfaces() -> str:
    """
    List all interfaces on the device with their IP addresses,
    status (up/down), and protocol state.
    Use this to see what interfaces exist and their current state.
    """
    try:
        with get_connection() as conn:
            output = conn.send_command("show ip interface brief", read_timeout=30)
            return f"Interfaces:\n{output}"
    except Exception as e:
        return f"Error: {str(e)}"


# ─────────────────────────────────────────────
# TOOL 3: get_routes
# ─────────────────────────────────────────────

@mcp.tool()
def get_routes() -> str:
    """
    Show the full IP routing table of the device including connected,
    static, and dynamic routes with their next hops and metrics.
    Use this to understand how traffic is being routed.
    """
    try:
        with get_connection() as conn:
            output = conn.send_command("show ip route", read_timeout=30)
            return f"Routing Table:\n{output}"
    except Exception as e:
        return f"Error: {str(e)}"


# ─────────────────────────────────────────────
# TOOL 4: get_arp_table
# ─────────────────────────────────────────────

@mcp.tool()
def get_arp_table() -> str:
    """
    Show the ARP table of the device — the mapping of IP addresses
    to MAC addresses for directly connected hosts.
    Use this to see which hosts are reachable on each interface.
    """
    try:
        with get_connection() as conn:
            output = conn.send_command("show arp", read_timeout=30)
            return f"ARP Table:\n{output}"
    except Exception as e:
        return f"Error: {str(e)}"


# ─────────────────────────────────────────────
# TOOL 5: get_running_config
# ─────────────────────────────────────────────

@mcp.tool()
def get_running_config() -> str:
    """
    Retrieve the full running configuration of the device.
    Use this to see all current settings including interfaces,
    routing, ACLs, and security configuration.
    """
    try:
        with get_connection() as conn:
            output = conn.send_command(
                "show running-config",
                read_timeout=60,
                expect_string=r"end"
            )
            return f"Running Config:\n{output}"
    except Exception as e:
        return f"Error: {str(e)}"


# ─────────────────────────────────────────────
# TOOL 6: configure_interface (WRITE TOOL)
# ─────────────────────────────────────────────

@mcp.tool()
def configure_interface(
    interface: str,
    ip_address: str,
    subnet_mask: str,
    description: str = ""
) -> str:
    """
    Configure an IP address and optional description on a network interface,
    and bring it up with 'no shutdown'.
    Use this to assign or change IP addresses on router interfaces.

    Args:
        interface: Interface name e.g. FastEthernet0/0, GigabitEthernet1/0
        ip_address: IP address to assign e.g. 192.168.1.1
        subnet_mask: Subnet mask e.g. 255.255.255.0
        description: Optional description for the interface
    """
    # Input validation
    if not re.match(r"^[A-Za-z]+[\d/\.]+$", interface):
        return "Error: Invalid interface name. Use format like FastEthernet0/0"

    if not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", ip_address):
        return "Error: Invalid IP address format."

    if not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", subnet_mask):
        return "Error: Invalid subnet mask format."

    # Validate IP octets are 0-255
    for octet in ip_address.split("."):
        if not 0 <= int(octet) <= 255:
            return "Error: IP address octets must be between 0 and 255."

    try:
        with get_connection() as conn:
            commands = [
                f"interface {interface}",
                f"ip address {ip_address} {subnet_mask}",
                "no shutdown",
            ]
            if description:
                commands.insert(1, f"description {description}")

            output = conn.send_config_set(commands)

            # Verify the change was applied
            verify = conn.send_command(
                f"show interface {interface}",
                read_timeout=30
            )

            conn.send_command("write memory", read_timeout=30)

            return (
                f"✅ Configuration applied to {interface}:\n"
                f"Commands sent:\n{chr(10).join(commands)}\n\n"
                f"Verification:\n{verify}"
            )
    except Exception as e:
        return f"Error applying configuration: {str(e)}"


# ─────────────────────────────────────────────
# TOOL 7: set_hostname (WRITE TOOL)
# ─────────────────────────────────────────────

@mcp.tool()
def set_hostname(hostname: str) -> str:
    """
    Change the hostname of the network device.
    Use this to rename the router for identification purposes.

    Args:
        hostname: New hostname for the device (letters, numbers, hyphens only)
    """
    if not re.match(r"^[A-Za-z0-9\-]{1,63}$", hostname):
        return "Error: Invalid hostname. Use only letters, numbers, and hyphens (max 63 chars)."

    try:
        with get_connection() as conn:
            output = conn.send_config_set([f"hostname {hostname}"])
            conn.send_command("write memory", read_timeout=30)
            return f"✅ Hostname changed to '{hostname}' successfully.\n{output}"
    except Exception as e:
        return f"Error: {str(e)}"


# ─────────────────────────────────────────────
# Run the server
# ─────────────────────────────────────────────

if __name__ == "__main__":
    mcp.run(transport="stdio")
