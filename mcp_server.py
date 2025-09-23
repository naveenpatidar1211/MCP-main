import uuid
import os
import logging
import base64
from gmail import GmailManager
from google_calendar import GoogleCalendarManager
from typing import List
from fastmcp import FastMCP
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

mcp = FastMCP("google assistant server")

client_id = os.getenv("CLIENT_ID")
client_secret = os.getenv("CLIENT_SECRET")
refresh_token = os.getenv("REFRESH_TOKEN")

# Instantiate managers
gmail_manager = GmailManager(
    client_id=client_id,
    client_secret=client_secret,
    refresh_token=refresh_token
)

calendar_manager = GoogleCalendarManager(
    client_id=client_id,
    client_secret=client_secret,
    refresh_token=refresh_token
)

# Gmail Tools

@mcp.tool()
def send_email(to: str, subject: str, body: str) -> str:
    """Send an email to the specified recipient with the given subject and body.
    
    Args:
        to: Recipient email address
        subject: Email subject
        body: Email body
    """
    try:
        sender = gmail_manager._get_user_email()
        message = MIMEMultipart()
        message['To'] = to
        message['From'] = sender
        message['Subject'] = subject
        message.attach(MIMEText(body, 'plain'))
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
        email_info = {'raw': raw_message}
        result = gmail_manager.send_email(email_info)
        return f"Email sent successfully: {result.get('id')}"
    except Exception as e:
        logger.error(f"Error sending email: {str(e)}")
        raise

@mcp.tool()
def create_draft(to: str, subject: str, body: str) -> str:
    """Create a draft email with the specified recipient, subject, and body.
    
    Args:
        to: Recipient email address
        subject: Email subject
        body: Email body
    """
    try:
        print("was here ###########")
        sender = gmail_manager._get_user_email()
        message = MIMEMultipart()
        message['To'] = to
        message['From'] = sender
        message['Subject'] = subject
        message.attach(MIMEText(body, 'plain'))
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
        email_info = {'raw': raw_message}
        result = gmail_manager.create_draft(email_info)
        return f"Draft created successfully: {result.get('id')}"
    except Exception as e:
        logger.error(f"Error creating draft: {str(e)}")
        raise

@mcp.tool()
def reply_to_email(thread_id: str, message_id: str, reply_body: str) -> str:
    """Reply to an email in the specified thread.
    
    Args:
        thread_id: The thread ID of the email
        message_id: The message ID of the email to reply to
        reply_body: The body of the reply
    """
    try:
        result = gmail_manager.reply_to_email(thread_id, message_id, reply_body)
        return f"Reply sent successfully: {result.get('id')}"
    except Exception as e:
        logger.error(f"Error replying to email: {str(e)}")
        raise

@mcp.tool()
def create_draft_reply(thread_id: str, message_id: str, reply_body: str) -> str:
    """Create a draft reply to an email in the specified thread.
    
    Args:
        thread_id: The thread ID of the email
        message_id: The message ID of the email to reply to
        reply_body: The body of the reply
    """
    try:
        result = gmail_manager.create_draft_reply(thread_id, message_id, reply_body)
        return f"Draft reply created successfully: {result.get('id')}"
    except Exception as e:
        logger.error(f"Error creating draft reply: {str(e)}")
        raise

@mcp.tool()
def add_label_to_thread(thread_id: str, labels: List[str]) -> str:
    """Add labels to an email thread.
    
    Args:
        thread_id: The thread ID of the email
        labels: List of label IDs to add
    """
    try:
        result = gmail_manager.add_label_to_thread(thread_id, labels)
        return f"Labels added successfully to thread {thread_id}"
    except Exception as e:
        logger.error(f"Error adding labels to thread: {str(e)}")
        raise

@mcp.tool()
def fetch_thread(thread_id: str) -> str:
    """Fetch an email thread.
    
    Args:
        thread_id: The thread ID to fetch
    """
    try:
        thread_data = gmail_manager.fetch_thread(thread_id)
        messages = thread_data['messages']
        result = []
        for msg in messages:
            subject = msg.get('subject', 'No subject')
            message_id = msg['id']
            result.append(f"ID: {message_id}, Subject: {subject}")
        return "\n".join(result)
    except Exception as e:
        logger.error(f"Error fetching thread: {str(e)}")
        raise

@mcp.tool()
def delete_email(message_id: str) -> str:
    """Delete an email.
    
    Args:
        message_id: The ID of the email to delete
    """
    try:
        gmail_manager.delete_email(message_id)
        return f"Email {message_id} deleted successfully"
    except Exception as e:
        logger.error(f"Error deleting email: {str(e)}")
        raise

@mcp.tool()
def create_label(name: str, label_list_visibility: str = "labelShow", message_list_visibility: str = "show") -> str:
    """Create a new label.
    
    Args:
        name: The name of the label
        label_list_visibility: Visibility in label list (labelShow, labelHide)
        message_list_visibility: Visibility in message list (show, hide)
    """
    try:
        label_info = {
            "labelListVisibility": label_list_visibility,
            "messageListVisibility": message_list_visibility,
            "name": name
        }
        result = gmail_manager.create_label(label_info)
        return f"Label created successfully: {result.get('id')}"
    except Exception as e:
        logger.error(f"Error creating label: {str(e)}")
        raise

@mcp.tool()
def fetch_labels() -> str:
    """Fetch all labels."""
    try:
        labels = gmail_manager.fetch_labels()
        result = []
        for label in labels:
            result.append(f"ID: {label['id']}, Name: {label['name']}")
        return "\n".join(result)
    except Exception as e:
        logger.error(f"Error fetching labels: {str(e)}")
        raise

@mcp.tool()
def delete_label(label_id: str) -> str:
    """Delete a label.
    
    Args:
        label_id: The ID of the label to delete
    """
    try:
        gmail_manager.delete_label(label_id)
        return f"Label {label_id} deleted successfully"
    except Exception as e:
        logger.error(f"Error deleting label: {str(e)}")
        raise

# Google Calendar Tools

@mcp.tool()
def list_calendars() -> str:
    """List all calendars."""
    try:
        calendars = calendar_manager.list_calendars()
        result = []
        for cal in calendars:
            result.append(f"ID: {cal['id']}, Summary: {cal['summary']}")
        return "\n".join(result)
    except Exception as e:
        logger.error(f"Error listing calendars: {str(e)}")
        raise

@mcp.tool()
def list_events(calendar_id: str = 'primary') -> str:
    """List events from a specified calendar.
    
    Args:
        calendar_id: The ID of the calendar (default is 'primary')
    """
    try:
        events = calendar_manager.list_events(calendar_id)
        result = []
        for event in events:
            summary = event.get('summary', 'No summary')
            start = event.get('start', {}).get('dateTime', 'No start time')
            result.append(f"ID: {event['id']}, Summary: {summary}, Start: {start}")
        return "\n".join(result)
    except Exception as e:
        logger.error(f"Error listing events: {str(e)}")
        raise

@mcp.tool()
def create_event(summary: str, start_time: str, end_time: str) -> str:
    """Create a new calendar event.
    
    Args:
        summary: The title of the event
        start_time: The start time in ISO format (e.g., '2024-09-12T19:30:00+05:30')
        end_time: The end time in ISO format
    """
    try:
        event_data = {
            "summary": summary,
            "start": {
                "dateTime": start_time,
                "timeZone": "Asia/Kolkata"
            },
            "end": {
                "dateTime": end_time,
                "timeZone": "Asia/Kolkata"
            }
        }
        result = calendar_manager.create_event(event_data=event_data)
        return f"Event created successfully: {result.get('htmlLink')}"
    except Exception as e:
        logger.error(f"Error creating event: {str(e)}")
        raise

@mcp.tool()
def update_event(event_id: str, summary: str, start_time: str, end_time: str) -> str:
    """Update an event's summary, start, and end times.
    
    Args:
        event_id: The ID of the event to update
        summary: New summary
        start_time: New start time in ISO format
        end_time: New end time in ISO format
    """
    try:
        updated_data = {
            "summary": summary,
            "start": {
                "dateTime": start_time,
                "timeZone": "Asia/Kolkata"
            },
            "end": {
                "dateTime": end_time,
                "timeZone": "Asia/Kolkata"
            }
        }
        result = calendar_manager.update_event(event_id, updated_data)
        return f"Event updated successfully: {result.get('htmlLink')}"
    except Exception as e:
        logger.error(f"Error updating event: {str(e)}")
        raise

@mcp.tool()
def delete_event(event_id: str) -> str:
    """Delete an event.
    
    Args:
        event_id: The ID of the event to delete
    """
    try:
        result = calendar_manager.delete_event(event_id)
        return result.get('message', 'Event deleted')
    except Exception as e:
        logger.error(f"Error deleting event: {str (e)}")
        raise

@mcp.tool()
def check_availability(time_min: str, time_max: str) -> str:
    """Check availability for a given time range.
    
    Args:
        time_min: Start time in ISO format
        time_max: End time in ISO format
    """
    try:
        result = calendar_manager.check_availability(time_min, time_max)
        busy_times = result.get('calendars', {}).get('primary', {}).get('busy', [])
        if not busy_times:
            return "Available during the specified time range."
        else:
            return f"Busy during: {busy_times}"
    except Exception as e:
        logger.error(f"Error checking availability: {str(e)}")
        raise

# New tools
@mcp.tool()
def list_emails(query: str, max_results: int = 10) -> str:
    """List emails based on a search query.
    
    Args:
        query: The search query (e.g., 'is:unread', 'from:someone@example.com')
        max_results: Maximum number of emails to return
    """
    try:
        message_list = gmail_manager.fetch_all_emails(query=query, max_results=max_results)
        if not message_list:
            return "No emails found."
        result = []
        for message in message_list:
            message_id = message['id']
            email_data = gmail_manager.fetch_email(message_id)
            subject = email_data.get('subject', 'No subject')
            result.append(f"ID: {message_id}, Subject: {subject}")
        return "\n".join(result)
    except Exception as e:
        logger.error(f"Error listing emails: {str(e)}")
        raise

@mcp.tool()
def read_email(message_id: str) -> str:
    """Read an email given its message ID.
    
    Args:
        message_id: The ID of the email to read
    """
    try:
        email_data = gmail_manager.fetch_email(message_id)
        subject = email_data.get('subject', 'No subject')
        from_ = email_data.get('from', 'Unknown sender')
        to = email_data.get('to', 'Unknown recipient')
        date = email_data.get('date', 'Unknown date')
        body = email_data.get('body', 'No body')
        return f"Subject: {subject}\nFrom: {from_}\nTo: {to}\nDate: {date}\n\nBody:\n{body}"
    except Exception as e:
        logger.error(f"Error reading email: {str(e)}")
        raise

@mcp.tool()
def schedule_meeting(summary: str, start_time: str, end_time: str, attendees: List[str]) -> str:
    """Schedule a meeting with the given details.
    
    Args:
        summary: The title of the meeting
        start_time: The start time in ISO format (e.g., '2024-09-12T19:30:00+05:30')
        end_time: The end time in ISO format
        attendees: List of email addresses of attendees
    """
    try:
        event_data = {
            "summary": summary,
            "start": {
                "dateTime": start_time,
                "timeZone": "Asia/Kolkata"
            },
            "end": {
                "dateTime": end_time,
                "timeZone": "Asia/Kolkata"
            },
            "attendees": [{"email": email} for email in attendees],
            "conferenceData": {
                "createRequest": {
                    "requestId": uuid.uuid4().hex,
                    "conferenceSolutionKey": {
                        "type": "hangoutsMeet"
                    }
                }
            }
        }
        result = calendar_manager.create_event(event_data=event_data, send_updates="all")
        return f"Meeting scheduled successfully: {result.get('htmlLink')}"
    except Exception as e:
        logger.error(f"Error scheduling meeting: {str(e)}")
        raise

if __name__ == "__main__":
    logger.info("Running MCP server with HTTP transport on port 8000...")
    mcp.run(transport="sse", port=5000)