"""WeChat MCP server (read-only) plus one-click installer. Standard library only."""
import json, os, shutil, subprocess, sys
from pathlib import Path

WIN = os.name == "nt"
HERE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
ROOT = HERE.parent
EXE = ".exe" if WIN else ""

def wx_path():
    return os.environ.get("WX_BIN") or str(ROOT / "bin" / ("wx" + EXE))

S = {"type": "string"}
N = {"type": "integer", "minimum": 1, "maximum": 500}

def tool(name, desc, props, required=()):
    return {"name": name, "description": desc,
            "inputSchema": {"type": "object", "properties": props,
                            "required": list(required), "additionalProperties": False},
            "annotations": {"readOnlyHint": True}}

TOOLS = [
    tool("recent_chats", "List recent WeChat conversations.", {}),
    tool("unread_chats", "List unread chats from people and groups.", {}),
    tool("find_contacts", "Find a contact or group by name.", {"query": S}, ["query"]),
    tool("chat_history", "Read messages from one chat.",
         {"chat": S, "limit": N, "since": S, "until": S}, ["chat"]),
    tool("search_messages", "Search messages by keyword. 'chat' narrows to one chat.",
         {"keyword": S, "chat": S, "limit": N, "since": S, "until": S}, ["keyword"]),
]

def build_args(name, a):
    opts = []
    if "limit" in a: opts += ["-n", str(max(1, min(int(a["limit"]), 500)))]
    for k, flag in (("since", "--since"), ("until", "--until")):
        if a.get(k): opts.append(f"{flag}={a[k]}")
    if name == "recent_chats": return ["sessions", "--json"]
    if name == "unread_chats": return ["unread", "--filter", "private,group", "--json"]
    if name == "find_contacts": return ["contacts", f"--query={a['query']}", "--json"]
    if name == "chat_history": return ["history", "--json", *opts, "--", a["chat"]]
    if name == "search_messages":
        if a.get("chat"): opts.append(f"--in={a['chat']}")
        return ["search", "--json", *opts, "--", a["keyword"]]
    raise ValueError("Unknown tool: " + name)

def call(name, a):
    try:
        p = subprocess.run([wx_path(), *build_args(name, a)], capture_output=True,
                           encoding="utf-8", errors="replace", timeout=120)
        text, bad = (p.stdout, False) if p.returncode == 0 else (p.stderr or p.stdout, True)
        if p.returncode == 0 and p.stderr.strip():
            text += "\nWarning: " + p.stderr.strip()
    except Exception as e:
        text, bad = f"Could not run WeChat reader: {e}", True
    if len(text) > 100_000:
        text = "Result too large. Use a smaller limit or a date range."
        bad = True
    return {"content": [{"type": "text", "text": text}], "isError": bad}

def handle(msg):
    m, p = msg.get("method"), msg.get("params") or {}
    if "id" not in msg: return None
    reply = {"jsonrpc": "2.0", "id": msg["id"]}
    if m == "initialize":
        reply["result"] = {"protocolVersion": p.get("protocolVersion", "2025-06-18"),
                           "capabilities": {"tools": {}},
                           "serverInfo": {"name": "wechat", "version": "0.1.0"}}
    elif m == "ping": reply["result"] = {}
    elif m == "tools/list": reply["result"] = {"tools": TOOLS}
    elif m == "tools/call": reply["result"] = call(p.get("name"), p.get("arguments") or {})
    else: reply["error"] = {"code": -32601, "message": "Method not found"}
    return reply

def serve():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    for line in sys.stdin:
        try: msg = json.loads(line)
        except ValueError: continue
        out = handle(msg)
        if out: print(json.dumps(out, ensure_ascii=False), flush=True)

def register(home, dest):
    """Add our entry to the personal marketplace without touching other plugins."""
    f = home / ".agents" / "plugins" / "marketplace.json"
    data = json.loads(f.read_text("utf-8")) if f.exists() else {
        "name": "personal", "interface": {"displayName": "My plugins"}, "plugins": []}
    if f.exists(): shutil.copy(f, f.with_suffix(".json.bak"))
    data["plugins"] = [x for x in data.get("plugins", []) if x.get("name") != "wechat"]
    data["plugins"].append({"name": "wechat",
        "source": {"source": "local", "path": "./" + dest.relative_to(home).as_posix()},
        "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
        "category": "Productivity"})
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, indent=2, ensure_ascii=False), "utf-8")

def install(home=None):
    home = home or Path.home()
    dest = home / ".codex" / "plugins" / "wechat"
    shutil.copytree(ROOT, dest, dirs_exist_ok=True)
    server = dest / "server" / ("wx-mcp" + EXE)
    (dest / "mcp.json").write_text(json.dumps({
        "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
        "mcpServers": {"wechat": {"type": "stdio", "command": str(server), "args": []}}
    }, indent=2), "utf-8")
    register(home, dest)
    return dest

def setup():
    print("This lets ChatGPT read the WeChat messages stored on THIS computer.")
    print("Messages that ChatGPT looks up are sent to OpenAI. Only use your own account.")
    if input("Type yes to continue: ").strip().lower() != "yes": return
    if sys.platform == "darwin":
        info = subprocess.run(["codesign", "-dvv", "/Applications/WeChat.app"],
                              capture_output=True, text=True)
        if info.returncode or "(runtime)" in info.stderr:
            print("\nYour copy of WeChat blocks this tool (or WeChat was not found).")
            print("Nothing was changed. Please ask the person who sent you this for help.")
            return
    dest = install()
    if sys.platform == "darwin":
        subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(dest)])
    input("\nOpen WeChat, log in, then press Enter. ")
    wx = str(dest / "bin" / ("wx" + EXE))
    if WIN:  # install.bat already runs us as administrator
        ok = subprocess.run([wx, "init"]).returncode == 0
    else:
        print("Enter your Mac password (nothing appears while you type).")
        ok = subprocess.run(["sudo", wx, "init"]).returncode == 0
        subprocess.run(["sudo", "chown", "-R", str(os.getuid()), str(Path.home() / ".wx-cli")])
    ok = ok and subprocess.run([wx, "sessions"], stdout=subprocess.DEVNULL).returncode == 0
    print("\nDone! Restart ChatGPT, open Plugins, choose 'My plugins', add WeChat." if ok else
          "\nWeChat setup did not finish. Take a screenshot of this window and send it for help.")

if __name__ == "__main__":
    if "--install" in sys.argv:
        try: setup()
        except Exception as e: print("Install failed:", e)
        input("\nPress Enter to close. ")
    else:
        serve()
