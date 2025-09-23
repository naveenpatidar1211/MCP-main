import os
import logging
import asyncio
from typing import List, Dict, Any, Union, Optional
from datetime import datetime, timedelta
import gradio as gr
from gradio.components.chatbot import ChatMessage
from fastmcp import Client
from openai import OpenAI
from dotenv import load_dotenv
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from openai import RateLimitError
from contextlib import asynccontextmanager
import json

# Load environment variables (optional, since API key is now user-provided)
load_dotenv()

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class UniversalMCPClientWrapper:
    def __init__(self):
        self.mcp_server_url = None
        self.openai_client = None  # Initialize later with user-provided key
        self.mcp_client = None
        self.client_session = None
        self.tools_cache = None
        self.server_info = None
        self.tools_cache_timestamp = None
        self.cache_ttl = timedelta(minutes=30)
        self.session_lock = asyncio.Lock()
        self.is_connected = False
        self.connection_timestamp = None

    async def connect(self, server_url: str, api_key: str) -> tuple:
        """Connect to the MCP server and establish a persistent session with user-provided API key."""
        try:
            # Initialize OpenAI client with user-provided API key
            self.openai_client = OpenAI(api_key=api_key)
            async with self.session_lock:
                if self.client_session:
                    try:
                        await self.client_session.__aexit__(None, None, None)
                    except Exception as e:
                        logger.warning(f"Error closing existing session: {e}")
                
                self.mcp_server_url = server_url
                self.mcp_client = Client(self.mcp_server_url)
                
                self.client_session = self.mcp_client.__aenter__()
                await self.client_session
                
                await self._refresh_tools_cache()
                
                self.is_connected = True
                self.connection_timestamp = datetime.now()
                
                tool_count = len(self.tools_cache) if self.tools_cache else 0
                status_msg = f"✅ Connected to MCP server! Discovered {tool_count} tools."
                
                return status_msg, self._generate_tools_display(), self._get_connection_status()
                
        except Exception as e:
            logger.error(f"Failed to connect to MCP server: {str(e)}")
            self.is_connected = False
            self.client_session = None
            error_msg = f"❌ Failed to connect: {str(e)}"
            return error_msg, self._generate_tools_display(), self._get_connection_status()

    async def _refresh_tools_cache(self):
        """Refresh the tools cache from the MCP server."""
        try:
            if not self.mcp_client:
                raise Exception("MCP client not initialized")
                
            response = await self.mcp_client.list_tools()
            self.tools_cache = [{
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.inputSchema
            } for tool in response]
            
            try:
                server_response = await self.mcp_client.get_server_info()
                self.server_info = {
                    "name": getattr(server_response, 'name', 'Unknown MCP Server'),
                    "version": getattr(server_response, 'version', 'Unknown'),
                    "description": getattr(server_response, 'description', 'No description available')
                }
            except:
                self.server_info = {
                    "name": "MCP Server",
                    "version": "Unknown",
                    "description": f"Remote MCP server with {len(self.tools_cache)} tools"
                }
            
            self.tools_cache_timestamp = datetime.now()
            logger.info(f"Tools cache refreshed with {len(self.tools_cache)} tools")
            
        except Exception as e:
            logger.error(f"Failed to refresh tools cache: {str(e)}")
            if not self.tools_cache:
                self.tools_cache = []

    def _generate_tools_display(self) -> str:
        """Generate dynamic tools display based on connected server."""
        if not self.is_connected:
            return """
# 🔌 No MCP Server Connected

Connect to any MCP server to discover available tools!

## 🚀 What Riddles:
- **Connect to any MCP server** (local or remote)
- **Discover tools automatically** from any MCP-compatible service
- **Use AI-powered tool orchestration** via OpenAI
- **Work with multiple tool categories** (web, files, APIs, databases, etc.)

## 🌐 Popular MCP Server Types:
- **Web & APIs**: HTTP requests, web scraping, API integration
- **File Systems**: File operations, document processing
- **Databases**: SQL queries, data management  
- **Email & Calendar**: Gmail, Outlook, scheduling
- **Development**: Code execution, Git operations, deployment
- **AI & ML**: Model inference, data processing
- **Custom Business Logic**: Your own tools and workflows

## 🔗 Quick Setup:
1. **Local Server**: `python your_mcp_server.py --port 8000`
2. **Remote Access**: Use ngrok for public access: `ngrok http 8000`  
3. **Connect**: Paste your server URL above and click Connect!

---
*Ready to discover what your MCP server can do? Just connect and explore!*
            """
        
        if not self.tools_cache:
            return """
# ⚡ Connected but No Tools Found

The MCP server is connected but no tools were discovered.
This might be normal for some server configurations.
            """
        
        server_name = self.server_info.get('name', 'MCP Server') if self.server_info else 'MCP Server'
        server_desc = self.server_info.get('description', '') if self.server_info else ''
        
        tools_by_category = self._categorize_tools()
        
        display_content = f"""
# 🎯 {server_name}

{server_desc}

**🔧 Discovered Tools**: {len(self.tools_cache)}  
**⚡ Status MICROSOFT**: Connected & Ready  
**🕒 Cache**: {self._get_cache_age()}

---

"""
        
        for category, tools in tools_by_category.items():
            if tools:
                display_content += f"## {category}\n\n"
                for tool in tools[:5]:
                    description = tool['description'][:100] + "..." if len(tool['description']) > 100 else tool['description']
                    display_content += f"**`{tool['name']}`**  \n{description}\n\n"
                
                if len(tools) > 5:
                    display_content += f"*...and {len(tools) - 5} more {category.lower()} tools*\n\n"
        
        display_content += self._generate_usage_examples()
        
        return display_content

    def _categorize_tools(self) -> Dict[str, List[Dict]]:
        """Categorize tools based on their names and descriptions."""
        categories = {
            "🌐 Web & API Tools": [],
            "📁 File & Data Tools": [],
            "📧 Communication Tools": [],
            "🔧 System Tools": [],
            "🤖 AI & ML Tools": [],
            "📊 Analytics Tools": [],
            "🔐 Security Tools": [],
            "🛠️ Development Tools": [],
            "📋 General Tools": []
        }
        
        for tool in self.tools_cache:
            name_lower = tool['name'].lower()
            desc_lower = tool['description'].lower()
            
            if any(word in name_lower or word in desc_lower for word in ['http', 'api', 'web', 'request', 'fetch', 'scrape', 'url']):
                categories["🌐 Web & API Tools"].append(tool)
            elif any(word in name_lower or word in desc_lower for word in ['file', 'read', 'write', 'csv', 'json', 'document', 'upload']):
                categories["📁 File & Data Tools"].append(tool)
            elif any(word in name_lower or word in desc_lower for word in ['email', 'mail', 'send', 'calendar', 'meeting', 'message']):
                categories["📧 Communication Tools"].append(tool)
            elif any(word in name_lower or word in desc_lower for word in ['system', 'process', 'command', 'shell', 'exec']):
                categories["🔧 System Tools"].append(tool)
            elif any(word in name_lower or word in desc_lower for word in ['ai', 'ml', 'model', 'predict', 'analyze', 'vision']):
                categories["🤖 AI & ML Tools"].append(tool)
            elif any(word in name_lower or word in desc_lower for word in ['chart', 'graph', 'report', 'stats', 'analytics']):
                categories["📊 Analytics Tools"].append(tool)
            elif any(word in name_lower or word in desc_lower for word in ['auth', 'token', 'security', 'encrypt', 'hash']):
                categories["🔐 Security Tools"].append(tool)
            elif any(word in name_lower or word in desc_lower for word in ['code', 'git', 'deploy', 'build', 'test', 'debug']):
                categories["🛠️ Development Tools"].append(tool)
            else:
                categories["📋 General Tools"].append(tool)
        
        return {k: v for k, v in categories.items() if v}

    def _generate_usage_examples(self) -> str:
        """Generate usage examples based on available tools."""
        if not self.tools_cache:
            return ""
        
        examples = []
        tool_names = [tool['name'] for tool in self.tools_cache]
        
        if any('email' in name.lower() or 'mail' in name.lower() for name in tool_names):
            examples.append("📧 'Send an email to team@company.com about the project update'")
        
        if any('calendar' in name.lower() or 'meeting' in name.lower() for name in tool_names):
            examples.append("📅 'Schedule a meeting with John tomorrow at 3 PM'")
        
        if any('file' in name.lower() or 'read' in name.lower() for name in tool_names):
            examples.append("📁 'Read the contents of the project report file'")
        
        if any('web' in name.lower() or 'http' in name.lower() or 'api' in name.lower() for name in tool_names):
            examples.append("🌐 'Make an API call to get the latest weather data'")
        
        if any('search' in name.lower() for name in tool_names):
            examples.append("🔍 'Search for information about renewable energy'")
        
        examples.extend([
            f"🛠️ 'Use the {tool_names[0]} tool to help me with...'",
            "💬 'What can you help me with using the available tools?'"
        ])
        
        if examples:
            return f"""
---

## 💡 Try These Commands:

{chr(10).join(f"- {example}" for example in examples[:6])}

*Ask me anything! I'll use the available tools to help you accomplish your tasks.*
"""
        return ""

    def _get_cache_age(self) -> str:
        """Get human-readable cache age."""
        if not self.tools_cache_timestamp:
            return "Unknown"
        
        age = datetime.now() - self.tools_cache_timestamp
        if age < timedelta(minutes=1):
            return f"{int(age.total_seconds())}s ago"
        else:
            return f"{int(age.total_seconds() // 60)}m ago"

    async def _get_tools(self) -> List[Dict[str, Any]]:
        """Get tools from cache or refresh if expired."""
        now = datetime.now()
        
        if (self.tools_cache is not None and 
            self.tools_cache_timestamp is not None and
            now - self.tools_cache_timestamp < self.cache_ttl):
            return self.tools_cache
        
        await self._refresh_tools_cache()
        return self.tools_cache or []

    async def _ensure_connection(self) -> bool:
        """Ensure the MCP client connection is active."""
        if not self.is_connected or not self.client_session:
            logger.warning("MCP client not connected")
            return False
        
        if (self.connection_timestamp and 
            datetime.now() - self.connection_timestamp > timedelta(hours=1)):
            logger.info("Connection is stale, attempting to reconnect...")
            if self.mcp_server_url:
                result, _, _ = await self.connect(self.mcp_server_url)
                return "✅" in result
        
        return True

    @retry(
        wait=wait_exponential(multiplier=1, min=4, max=10),
        stop=stop_after_attempt(5),
        retry=retry_if_exception_type(RateLimitError)
    )
    def _make_openai_request(self, openai_messages, mcp_tool):
        """Make a request to OpenAI with retry logic for rate limits."""
        return self.openai_client.responses.create(
            model="gpt-4.1",
            input=openai_messages,
            tools=[mcp_tool]
        )

    async def process_message(self, message: str, history: List[Union[Dict[str, Any], ChatMessage]]) -> tuple:
        """Process a user message using the OpenAI API with MCP tools."""
        if self.openai_client is None:
            return history + [
                {"role": "user", "content": message},
                {"role": "assistant", "content": "❌ Please provide your OpenAI API key and connect to an MCP server."}
            ], gr.Textbox(value="")
        
        if not await self._ensure_connection():
            return history + [
                {"role": "user", "content": message},
                {"role": "assistant", "content": "❌ Please connect to an MCP server first. Enter your server URL above and click 'Connect & Discover Tools'!"}
            ], gr.Textbox(value="")
        
        try:
            tools = await self._get_tools()
            if not tools:
                logger.warning("No tools available from MCP server")
            
            openai_messages = self._convert_history_to_openai_format(history)
            openai_messages.append({"role": "user", "content": message})
            
            server_name = self.server_info.get('name', 'mcp_server') if self.server_info else 'mcp_server'
            mcp_tool = {
                "type": "mcp",
                "server_label": server_name.lower().replace(' ', '_'),
                "server_url": f"{self.mcp_server_url}",
                "require_approval": "never"
            }
            
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None, 
                self._make_openai_request, 
                openai_messages, 
                mcp_tool
            )
            
            result_messages = self._process_openai_response(response)
            
            return history + [{"role": "user", "content": message}] + result_messages, gr.Textbox(value="")
        
        except Exception as e:
            logger.error(f"Error processing message: {str(e)}")
            error_message = f"❌ Error: {str(e)}"
            return history + [
                {"role": "user", "content": message},
                {"role": "assistant", "content": error_message}
            ], gr.Textbox(value="")

    def _convert_history_to_openai_format(self, history: List[Union[Dict[str, Any], ChatMessage]]) -> List[Dict[str, str]]:
        """Convert history to OpenAI format."""
        openai_messages = []
        
        tool_descriptions = []
        if self.tools_cache:
            for tool in self.tools_cache[:10]:
                tool_descriptions.append(f"- {tool['name']}: {tool['description']}")
        
        tools_context = "\n".join(tool_descriptions) if tool_descriptions else "No specific tools available."
        server_name = self.server_info.get('name', 'the MCP server') if self.server_info else 'the MCP server'
        
        system_message = {
            "role": "system",
            "content": f"""You are a helpful AI assistant connected to {server_name}. You have access to the following tools through MCP:

{tools_context}
=======
for using the tools that manages calendar here is todays date - {str(datetime.now())}

Use these tools to help users accomplish their tasks. Be conversational, helpful, and explain what you're doing when using tools. If a user asks what you can do, describe the capabilities based on the available tools."""
        }
        openai_messages.append(system_message)
        
        for msg in history:
            if isinstance(msg, ChatMessage):
                role, content = msg.role, msg.content
            else:
                role, content = msg.get("role"), msg.get("content")
            
            if role in ["user", "assistant"] and content:
                openai_messages.append({"role": role, "content": content})
        
        return openai_messages

    def _process_openai_response(self, response) -> List[Dict[str, str]]:
        """Process OpenAI response and return formatted messages."""
        result_messages = []
        
        message = response.output_text
        
        result_messages.append({
            "role": "assistant",
            "content": message
        })
        
        return result_messages

    def _get_connection_status(self) -> str:
        """Get detailed connection status."""
        if not self.is_connected:
            return "❌ Not connected to any MCP server"
        
        tools_count = len(self.tools_cache) if self.tools_cache else 0
        server_name = self.server_info.get('name', 'MCP Server') if self.server_info else 'MCP Server'
        
        connection_time = ""
        if self.connection_timestamp:
            conn_age = datetime.now() - self.connection_timestamp
            if conn_age < timedelta(minutes=1):
                connection_time = f"Connected {int(conn_age.total_seconds())}s ago"
            else:
                connection_time = f"Connected {int(conn_age.total_seconds() // 60)}m ago"
        
        return f"✅ {server_name} • {tools_count} tools • {connection_time}"

    async def refresh_tools_and_status(self) -> tuple:
        """Refresh tools cache and return updated displays."""
        if self.is_connected:
            await self._refresh_tools_cache()
        
        return self._generate_tools_display(), self._get_connection_status()

    async def disconnect(self):
        """Properly disconnect from the MCP server."""
        async with self.session_lock:
            if self.client_session:
                try:
                    await self.client_session.__aexit__(None, None, None)
                    logger.info("MCP session closed successfully")
                except Exception as e:
                    logger.warning(f"Error closing MCP session: {e}")
                finally:
                    self.client_session = None
                    self.is_connected = False
                    self.connection_timestamp = None
                    self.tools_cache = None
                    self.server_info = None

    def __del__(self):
        """Cleanup on deletion."""
        if self.client_session:
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(self.disconnect())
            except Exception:
                pass

def create_gradio_interface():
    """Create the enhanced Gradio interface."""
    client = UniversalMCPClientWrapper()
    
    async def async_connect(server_url, api_key):
        return await client.connect(server_url, api_key)
    
    async def async_process_message(message, history):
        return await client.process_message(message, history)
    
    async def async_refresh_tools_and_status():
        return await client.refresh_tools_and_status()
    
    def sync_connect(server_url, api_key):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(async_connect(server_url, api_key))
        finally:
            loop.close()
    
    def sync_process_message(message, history):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(async_process_message(message, history))
        finally:
            loop.close()
    
    def sync_refresh_tools_and_status():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(async_refresh_tools_and_status())
        finally:
            loop.close()
    
    custom_css = """
    .container { max-width: 1400px; margin: auto; }
    .hero-section { 
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
        color: white; 
        padding: 20px; 
        border-radius: 10px; 
        margin-bottom: 20px;
        text-align: center;
    }
    .status-connected { 
        background: linear-gradient(90deg, #4CAF50, #45a049); 
        color: white; 
        padding: 10px; 
        border-radius: 5px; 
        font-weight: bold;
    }
    .status-disconnected { 
        background: linear-gradient(90deg, #f44336, #da190b); 
        color: white; 
        padding: 10px; 
        border-radius: 5px; 
        font-weight: bold;
    }
    .tools-panel {  
        border-radius: 10px; 
        padding: 15px; 
        height: 600px; 
        overflow-y: auto;
    }
    .quick-connect { 
        padding: 15px; 
        border-radius: 8px; 
        border-left: 4px solid #2196f3;
        margin: 10px 0;
    }
    """
    
    with gr.Blocks(
        title="Universal MCP Client", 
        theme=gr.themes.Soft(),
        css=custom_css
    ) as demo:
        
        gr.HTML("""
        <div class="hero-section">
            <h1>🚀 Universal MCP Client</h1>
            <p>Connect to any Model Context Protocol (MCP) server and unlock powerful AI tool orchestration!</p>
            <p><strong>🌟 Discover • Connect • Execute</strong></p>
        </div>
        """)
        
        with gr.Group():
            gr.Markdown("### 🔌 Connection Settings")
            with gr.Row():
                api_key = gr.Textbox(
                    label="🔑 OpenAI API Key",
                    placeholder="Enter your OpenAI API key",
                    type="password",
                    info="Required for AI functionality. Do not share your key."
                )
                server_url = gr.Textbox(
                    label="🌐 MCP Server URL",
                    placeholder="http://localhost:8000 or https://your-ngrok-url.ngrok.io",
                    info="Enter any MCP-compatible server URL"
                )
            connect_btn = gr.Button("🔌 Connect & Discover Tools", variant="primary")
        
        status = gr.HTML(
            value='<div class="status-disconnected">❌ Not connected to any MCP server</div>'
        )
        
        gr.HTML("""
        <div class="quick-connect">
            <strong>🚀 Quick Setup Examples:</strong><br>
            • <strong>Local:</strong> <code>http://localhost:8000</code><br>
            • <strong>ngrok:</strong> <code>https://abc123.ngrok.io</code><br>
            • <strong>Railway/Heroku:</strong> <code>https://your-app.railway.app</code><br>
            <em>💡 Tip: Use <a href="https://ngrok.com" target="_blank">ngrok</a> to expose your local MCP server publicly!</em>
        </div>
        """)
        
        with gr.Row():
            with gr.Column(scale=2):
                chatbot = gr.Chatbot(
                    value=[],
                    height=600,
                    type="messages",
                    show_copy_button=True,
                    avatar_images=("👤", "🤖"),
                    bubble_full_width=False,
                    placeholder="Connect to an MCP server to start chatting! 🚀"
                )
                
                with gr.Row():
                    msg = gr.Textbox(
                        label="💬 Chat with your MCP tools",
                        placeholder="Once connected, ask me to use any available tools! E.g., 'What can you help me with?' or 'Use the email tool to...'",
                        scale=4,
                        lines=2
                    )
                    submit_btn = gr.Button("Send", variant="primary", scale=1)
                
                with gr.Row():
                    clear_btn = gr.Button("🗑️ Clear Chat", variant="secondary")
                    examples_btn = gr.Button("💡 Show Examples", variant="secondary")
            
            with gr.Column(scale=1):
                tools_display = gr.Markdown(
                    client._generate_tools_display(),
                    elem_classes=["tools-panel"]
                )
                
                refresh_btn = gr.Button("🔄 Refresh Tools", variant="secondary", size="sm")
                
                gr.HTML("""
                <div style="margin-top: 20px; padding: 15px; background: #f0f9ff; border-radius: 8px; font-size: 12px;">
                    <strong>🌐 Learn More:</strong><br>
                    • <a href="https://gofastmcp.com/" target="_blank">GoFastMCP.com</a> - MCP Server Examples<br>
                    • <a href="https://github.com/modelcontextprotocol" target="_blank">MCP Protocol</a> - Official Specification<br>
                    • <a href="https://ngrok.com" target="_blank">ngrok</a> - Local Tunneling Tool<br><br>
                    
                    <strong>🔧 This Space:</strong><br>
                    Universal MCP client ready for any server!<br>
                    <em>Perfect for testing and exploring MCP capabilities.</em>
                </div>
                """)
        
        def show_examples():
            return [
                {"role": "assistant", "content": "🎯 **Welcome!** Here are some example commands you can try once connected:"},
                {"role": "assistant", "content": "💬 **General:** 'What tools do you have available?' or 'What can you help me with?'"},
                {"role": "assistant", "content": "🔧 **Tool Usage:** 'Use the [tool_name] to help me with...' (replace with actual tool name)"},
                {"role": "assistant", "content": "📋 **Specific Tasks:** Depends on your connected MCP server - could be emails, files, APIs, databases, etc.!"},
                {"role": "assistant", "content": "🚀 **Pro Tip:** The AI will automatically choose the right tools based on your request!"}
            ], gr.Textbox(value="")
        
        def handle_connect(server_url, api_key):
            if not api_key.strip():
                return '<div class="status-disconnected">❌ Please provide your OpenAI API key</div>', client._generate_tools_display()
            try:
                status_msg, tools_html, status_html = sync_connect(f"{server_url}/sse", api_key)
                if "✅" in status_msg:
                    status_display = f'<div class="status-connected">{status_html}</div>'
                else:
                    status_display = f'<div class="status-disconnected">{status_html}</div>'
                return status_display, tools_html
            except Exception as e:
                error_status = f'<div class="status-disconnected">❌ Connection failed: {str(e)}</div>'
                return error_status, client._generate_tools_display()
        
        connect_btn.click(
            handle_connect,
            inputs=[server_url, api_key],
            outputs=[status, tools_display]
        )
        
        refresh_btn.click(
            sync_refresh_tools_and_status,
            outputs=[tools_display, status]
        )
        
        msg.submit(
            sync_process_message,
            inputs=[msg, chatbot],
            outputs=[chatbot, msg]
        )
        
        submit_btn.click(
            sync_process_message,
            inputs=[msg, chatbot],
            outputs=[chatbot, msg]
        )
        
        clear_btn.click(
            lambda: [],
            outputs=chatbot
        )
        
        examples_btn.click(
            show_examples,
            outputs=[chatbot, msg]
        )
    
    return demo

if __name__ == "__main__":
    print("🚀 Starting Universal MCP Client...")
    print("🌟 Ready to connect to any MCP server!")
    print("🔑 Please provide your OpenAI API key in the interface to use the AI features.")

    interface = create_gradio_interface()
    interface.queue(max_size=20)
    interface.launch(
        debug=True,
        share=False,
        server_name="127.0.0.1",
        server_port=7860
    )