# MCP Client and Server Project

This project consists of an MCP client and server implementation using OpenAI's language model and Gradio interface. The server integrates tools for Gmail and Google Calendar.

## Project Structure

- **client.py**: MCP client with OpenAI LLM and Gradio interface.
- **mcp_server.py**: Contains all tools and runs the MCP server.
- **gmail.py**: Classes for Gmail tool integration.
- **google_calendar.py**: Classes for Google Calendar tool integration.
- **requirements.txt**: Python dependencies.

## Setup Instructions

1. **Install Dependencies**:
   Ensure you have Python installed. Install the required packages using:
   ```bash
   pip install -r requirements.txt
   ```

2. **Environment Variables**:
   Create a `.env` file in the project root with the following variables:
   ```
   OPENAI_API_KEY=your-openai-api-key
   CLIENT_ID=your-google-client-id
   CLIENT_SECRET=your-google-client-secret
   REFRESH_TOKEN=your-google-refresh-token
   ```

3. **Running the Project**:
   - Open two terminal windows.
   - In the first terminal, run the MCP server:
     ```bash
     python mcp_server.py
     ```
   - In the second terminal, run the MCP client:
     ```bash
     python client.py
     ```

4. **Connect Client to Server**:
   - Since the client uses OpenAI, which only connects to remote MCP servers with a public URL, you need to expose the MCP server's port 8000 using ngrok:
     ```bash
     ngrok http 8000
     ```
   - Use the ngrok URL to connect the client from the client's UI after it is running.

## Additional Information

- The client provides a user-friendly interface for interacting with the MCP server and its tools.
- The server includes tools for sending emails, managing calendar events, and more.

For more details, refer to the source code and comments within each file.
