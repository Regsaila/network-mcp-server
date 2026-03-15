# Network MCP Server

A Model Context Protocol (MCP) server that exposes tools for managing a Cisco IOS router, connected to an AI agent powered by Anthropic Claude.

---

## Architecture

```
Claude Agent (agent.py)
       │
       │  MCP (stdio)
       ▼
Network MCP Server (server.py)
       │
       │  Telnet (console port)
       ▼
Cisco IOS Router (GNS3 / c7200)
```

- **agent.py** — LangChain + LangGraph ReAct agent that loads tools from the MCP server
- **server.py** — FastMCP server exposing 7 network tools via stdio transport
- **Netmiko** — handles the telnet connection to the router console port

---

## Lab Environment

- **Simulator:** GNS3 with Cisco c7200 IOS router
- **Connection:** Telnet to GNS3 console port (127.0.0.1:5016)
- **No SSH/IP needed** — connects directly via GNS3's console port

---

## Tools Implemented

| Tool | Type | Description |
|------|------|-------------|
| `get_device_info` | Read | Hostname, IOS version, uptime, model |
| `get_interfaces` | Read | All interfaces with IP and up/down status |
| `get_routes` | Read | Full IP routing table |
| `get_arp_table` | Read | ARP mappings (IP to MAC) |
| `get_running_config` | Read | Full running configuration |
| `configure_interface` | **Write** | Assign IP address to an interface |
| `set_hostname` | **Write** | Change the router hostname |

---

## How to Run

### 1. Clone the repo
```bash
git clone https://github.com/Regsaila/network-mcp-server.git
cd network-mcp-server
```

### 2. Create and activate virtual environment
```bash
python -m venv venv
source venv/bin/activate     # Mac/Linux
venv\Scripts\activate        # Windows
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set up environment variables
Create a `.env` file:
```
ANTHROPIC_API_KEY=your-key-here
DEVICE_HOST=127.0.0.1
DEVICE_PORT=5016
```

### 5. Start your GNS3 router
Make sure your Cisco IOS router is running in GNS3 and note its console port number.

### 6. Run the agent
```bash
python agent.py
```

---

## Example Interactions

```
You: What device am I connected to?
NetBot: [calls get_device_info]
        You're connected to R1, a Cisco 7200 VXR running IOS 15.2(4)S3.
        Uptime is 2 hours, 14 minutes.

You: Show me all the interfaces
NetBot: [calls get_interfaces]
        FastEthernet0/0 — 10.0.0.100/24 — up/up
        GigabitEthernet1/0 — unassigned — admin down
        GigabitEthernet2/0 — unassigned — admin down

You: Configure GigabitEthernet1/0 with IP 10.1.1.1/24
NetBot: [calls configure_interface]
        ✅ Applied IP 10.1.1.1 255.255.255.0 to GigabitEthernet1/0
        Interface is now up/up.

You: Verify the routing table
NetBot: [calls get_routes]
        C  10.0.0.0/24 is directly connected, FastEthernet0/0
        C  10.1.1.0/24 is directly connected, GigabitEthernet1/0
```

---

## Security Considerations

- Credentials stored in `.env` — never hardcoded
- All tool inputs validated with regex before sending to device
- Write tools verify changes were applied after execution
- `.env` and `venv/` excluded from version control via `.gitignore`
- Console-only access — no network exposure required

---

## Reflection

Building this MCP server taught me how the Model Context Protocol creates a clean separation between the AI agent and the tools it uses. The most interesting part was realizing that the agent reads tool docstrings to decide when and how to use each tool — writing clear, specific descriptions is as important as writing the tool logic itself. The hardest part was getting the network connectivity working between Windows, GNS3, and the router; the solution was to bypass SSH entirely and connect directly via the GNS3 console port using Netmiko's telnet driver. If I had more time, I would add OSPF neighbor monitoring, interface traffic statistics, and ACL management tools.
