# Network MCP Server

A Model Context Protocol (MCP) server that exposes tools for managing a Cisco IOS router, connected to an AI agent powered by Anthropic Claude.

---

## Architecture
```
Claude Agent (agent_socket.py)
       │
       │  LangChain Tools (direct)
       ▼
Socket Telnet Layer
       │
       │  Telnet (console port)
       ▼
Cisco IOS Router (GNS3 / c7200)
```

- **agent_socket.py** — LangChain + LangGraph ReAct agent with 7 built-in network tools
- **server.py** — FastMCP server exposing the same tools via MCP stdio transport
- **Socket Telnet** — raw Python socket connection to GNS3 console port (no SSH required)

---

## Lab Environment

- **Simulator:** GNS3 with Cisco c7200 IOS router (IOS 15.2(4)S3)
- **Connection:** Raw socket telnet to GNS3 console port (127.0.0.1:5016)
- **No SSH or network bridging needed** — connects directly via GNS3's console port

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
- Open GNS3 and start the Cisco c7200 router
- Note the console port number (right-click router → Properties)
- Update `DEVICE_PORT` in `.env` if different from 5016

### 6. Run the agent
```bash
python agent_socket.py
```

---

## Example Conversation
```
🌐 NetBot — Network Engineer AI Agent
   Powered by Claude + LangChain + Socket Telnet
   Type 'quit' to exit.

Testing connection to router...
✅ Connected!

You: What device am I connected to?
NetBot: You're connected to R1, a Cisco 7200 Series router running IOS 15.2(4)S3
        with the Advanced Enterprise feature set. Uptime is 43 minutes.

You: Show me all the interfaces
NetBot: Here's the current interface status:

        Interface           IP Address    Status    Protocol
        FastEthernet0/0     10.0.0.100    up        up
        GigabitEthernet1/0  unassigned    admin dn  down
        GigabitEthernet2/0  unassigned    admin dn  down
        GigabitEthernet3/0  unassigned    admin dn  down
        GigabitEthernet4/0  unassigned    admin dn  down

You: Show me the routing table
NetBot: The router has one connected route:
        C  10.0.0.0/24 via FastEthernet0/0
        L  10.0.0.100/32 (local)
        No default gateway is set.

You: Configure GigabitEthernet1/0 with IP address 10.1.1.1 and subnet mask 255.255.255.0
NetBot: ✅ GigabitEthernet1/0 successfully configured with 10.1.1.1/24.
        Interface is now up/up. Configuration saved to memory.

You: Show me the interfaces again to verify the change
NetBot: Change verified!
        Interface           IP Address    Status    Protocol
        FastEthernet0/0     10.0.0.100    up        up
        GigabitEthernet1/0  10.1.1.1      up        up  ✅
        GigabitEthernet2/0  unassigned    admin dn  down
        GigabitEthernet3/0  unassigned    admin dn  down
        GigabitEthernet4/0  unassigned    admin dn  down

You: quit
NetBot: Goodbye! 👋
```

---

## Security Considerations

- API key and device credentials stored in `.env` — never hardcoded
- All tool inputs validated with regex before sending to device
- Write tools verify changes were applied after execution
- `.env` and `venv/` excluded from version control via `.gitignore`
- Console-only access — no network exposure required, no open ports

---

## Reflection

Building this MCP server taught me how the Model Context Protocol creates a clean separation between the AI agent and the tools it uses. The most interesting part was seeing the ReAct loop in action — the agent reads tool descriptions to decide when to call each tool, reasons over the output, then decides what to do next, all without manual instruction. The hardest part was getting reliable connectivity between Windows, GNS3, and the Cisco router — SSH and Netmiko both failed due to Python 3.13 compatibility and Windows networking limitations, so the solution was to bypass them entirely and connect directly via raw Python sockets to GNS3's console port. If I had more time, I would add OSPF neighbor monitoring, interface traffic statistics, ACL management tools, and a web UI for the agent.
