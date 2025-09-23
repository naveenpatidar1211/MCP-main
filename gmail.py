import os
import base64
import requests
import json
from typing import List, Dict, Any, Optional
from urllib.parse import urlencode
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.parser import Parser

class GmailManager:
    def __init__(self, client_id: str, client_secret: str, refresh_token: str) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.token_uri = "https://oauth2.googleapis.com/token"
        self.base_url = "https://www.googleapis.com/gmail/v1/users/me"
        self.access_token = self.get_access_token()

    def get_access_token(self) -> Optional[str]:
        url = self.token_uri
        body = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": self.refresh_token,
            "grant_type": "refresh_token"
        }
        headers = {
            "Content-Type": "application/x-www-form-urlencoded"
        }
        response = requests.post(url, data=urlencode(body), headers=headers)
        
        if response.status_code == 200:
            return response.json().get('access_token')
        else:
            print(f"Error obtaining access token: {response.status_code} - {response.text}")
            return None

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }

    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        if response.status_code in (200, 201):
            return response.json()
        else:
            response.raise_for_status()

    def _get_reply_to_address(self, message: Dict[str, Any]) -> str:
        # Try to get 'Reply-To' header, fallback to 'From' if not present
        reply_to = self._get_header_value(message, 'Reply-To')
        if reply_to:
            return reply_to
        return self._get_header_value(message, 'From')

    def _get_user_email(self) -> str:
        # Fetch user's email address
        url = f"{self.base_url}/profile"
        response = self._make_request('get', url)
        return response.get('emailAddress', '')

    def _get_header_value(self, message: Dict[str, Any], header_name: str) -> Optional[str]:
        headers = message.get('payload', {}).get('headers', [])
        for header in headers:
            if header['name'].lower() == header_name.lower():
                return header['value']
        return None

    def _make_request(self, method: str, url: str, headers: Optional[Dict[str, str]] = None, data: Optional[Dict[str, Any]] = None, retry: bool = True) -> Any:
        if not self.access_token:
            raise Exception("No access token available")
        
        if headers is None:
            headers = self._headers()

        response = None
        try:
            if method.lower() == 'get':
                response = requests.get(url, headers=headers)
            elif method.lower() == 'post':
                response = requests.post(url, headers=headers, json=data)
            elif method.lower() == 'patch':
                response = requests.patch(url, headers=headers, json=data)
            elif method.lower() == 'delete':
                response = requests.delete(url, headers=headers)
            else:
                raise ValueError("Unsupported HTTP method")

            response.raise_for_status()  # Raise an exception for HTTP errors

        except requests.exceptions.HTTPError as e:
            if response.status_code == 401 and retry:
                print("Access token expired, refreshing token and retrying request.")
                self.access_token = self.get_access_token()
                headers['Authorization'] = f'Bearer {self.access_token}'

                return self._make_request(method, url, headers, data, retry=False)
            else:
                print(f"Request failed: {e}")
                raise

        return response.json() if response and response.content else None
    
    def _find_text_part(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Recursively find the first 'text/plain' part in the payload.
        Returns the part if found, else None.
        """
        if 'parts' in payload:
            for part in payload['parts']:
                if part['mimeType'] == 'text/plain':
                    return part
                # Recurse into subparts (e.g., for multipart/alternative)
                subpart = self._find_text_part(part)
                if subpart:
                    return subpart
        return None
    
    def _decode_message(self, message_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Decode the message body and extract fields from the Gmail API response.
        """
        # Extract headers directly from the API response
        subject = self._get_header_value(message_data, 'Subject')
        from_ = self._get_header_value(message_data, 'From')
        to = self._get_header_value(message_data, 'To')
        date = self._get_header_value(message_data, 'Date')

        # Find and decode the text body
        text_part = self._find_text_part(message_data['payload'])
        if text_part and 'data' in text_part['body']:
            raw_body = text_part['body']['data']
            # Decode base64url-encoded data to text
            body_bytes = base64.urlsafe_b64decode(raw_body.replace('-', '+').replace('_', '/'))
            body = body_bytes.decode('utf-8', errors='replace')
        elif 'data' in message_data['payload']['body']:
            # Fallback for single-part emails
            raw_body = message_data['payload']['body']['data']
            body_bytes = base64.urlsafe_b64decode(raw_body.replace('-', '+').replace('_', '/'))
            body = body_bytes.decode('utf-8', errors='replace')
        else:
            body = "No text body found"

        # Construct the decoded message dictionary
        message_fields = {
            'id': message_data['id'],
            'threadId': message_data['threadId'],
            'subject': subject,
            'from': from_,
            'to': to,
            'date': date,
            'body': body
        }
        
        return message_fields
    
    def _fetch_mail(self, message_id: str) -> Dict[str, Any]:
        url = f"{self.base_url}/messages/{message_id}"
        return self._make_request('get', url)

    def send_email(self, email_info: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}/messages/send"
        # raw_email = base64.urlsafe_b64encode(email_info['raw'].encode('utf-8')).decode('utf-8')
        data = {
            "raw": email_info['raw']
        }
        return self._make_request('post', url, data=data)
    
    def create_draft(self, email_info: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}/drafts"
        # raw_email = base64.urlsafe_b64encode(email_info['raw'].encode('utf-8')).decode('utf-8')
        data = {
            "message": {
                "raw": email_info['raw']
            }
        }
        return self._make_request('post', url, data=data)
    
    def reply_to_email(self, thread_id: str, message_id: str, reply_body: str, subject: str = None) -> Dict[str, Any]:
        # Fetch the original message to get necessary headers
        original_message = self._fetch_mail(message_id)
        
        # Create a new message
        message = MIMEMultipart()
        message['To'] = self._get_reply_to_address(original_message)
        message['From'] = self._get_user_email()
        
        if subject:
            message['Subject'] = subject
        else:
            # If no subject provided, use "Re: " + original subject
            original_subject = self._get_header_value(original_message, 'Subject')
            message['Subject'] = f"Re: {original_subject}" if original_subject else "Re: "
        
        # Set necessary headers for reply
        message['In-Reply-To'] = self._get_header_value(original_message, 'Message-ID')
        message['References'] = self._get_header_value(original_message, 'Message-ID')
        
        # Add the reply body
        message.attach(MIMEText(reply_body, 'plain'))
        
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
        
        # Construct the request body
        body = {
            'raw': raw_message,
            'threadId': thread_id
        }
        
        url = f"{self.base_url}/messages/send"
        return self._make_request('post', url, data=body)
    
    def create_draft_reply(self, thread_id: str, message_id: str, reply_body: str, subject: str = None) -> Dict[str, Any]:
        # Fetch the original message to get necessary headers
        original_message = self._fetch_mail(message_id)
        
        # Create a new message
        message = MIMEMultipart()
        message['To'] = self._get_reply_to_address(original_message)
        message['From'] = self._get_user_email()
        
        if subject:
            message['Subject'] = subject
        else:
            # If no subject provided, use "Re: " + original subject
            original_subject = self._get_header_value(original_message, 'Subject')
            message['Subject'] = f"Re: {original_subject}" if original_subject else "Re: "
        
        # Set necessary headers for reply
        message['In-Reply-To'] = self._get_header_value(original_message, 'Message-ID')
        message['References'] = self._get_header_value(original_message, 'Message-ID')
        
        # Add the reply body
        message.attach(MIMEText(reply_body, 'plain'))
        
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
        
        # Construct the request body
        body = {
            'message': {
                'raw': raw_message,
                'threadId': thread_id
            }
        }
        
        url = f"{self.base_url}/drafts"
        return self._make_request('post', url, data=body)

    def add_label_to_thread(self, thread_id: str, labels: list) -> Dict[str, Any]:
        url = f"{self.base_url}/threads/{thread_id}/modify"
        data = {
            "addLabelIds": labels,  # List of labels to add
            "removeLabelIds": []  # List of labels to remove (empty in this case)
        }


        return self._make_request('post', url, data=data)

    def fetch_email(self, message_id: str) -> Dict[str, Any]:
        url = f"{self.base_url}/messages/{message_id}"
        message_data = self._make_request('get', url)
        
        # Decode the message
        message_data = self._decode_message(message_data)
        return message_data
        

    def fetch_all_emails(self, 
                     label_ids: Optional[List[str]] = None, 
                     query: Optional[str] = None, 
                     max_results: Optional[int] = None, 
                     page_token: Optional[str] = None) -> List[Dict[str, Any]]:
        
        url = f"{self.base_url}/messages"

        # query examples
        # 1. "is:unread"
        # 2. "from:someone@example.com"
        # 3. "after:2024/01/01 before:2024/02/01" 
    
        # Add query parameters to URL
        params = []
        if label_ids:
            params.append(f"labelIds={','.join(label_ids)}")
        if query:
            params.append(f"q={query}")
        if max_results:
            params.append(f"maxResults={max_results}")
        if page_token:
            params.append(f"pageToken={page_token}")

        # Join parameters and append to URL
        if params:
            url += '?' + '&'.join(params)

        return self._make_request('get', url).get('messages', [])
    
    def fetch_thread(self, thread_id: str) -> Dict[str, Any]:
        url = f"{self.base_url}/threads/{thread_id}"
        thread_data = self._make_request('get', url)
        
        # Fetch and decode messages in the thread
        messages = []
        for message in thread_data['messages']:
            messages.append(self._decode_message(message))
        
        thread_data['messages'] = messages
        return thread_data

    def delete_email(self, message_id: str) -> None:
        url = f"{self.base_url}/messages/{message_id}"
        self._make_request('delete', url)
        print("Email deleted successfully.")

    def create_label(self, label_info: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}/labels"
        return self._make_request('post', url, data=label_info)

    def fetch_labels(self) -> List[Dict[str, Any]]:
        url = f"{self.base_url}/labels"
        return self._make_request('get', url).get('labels', [])

    def delete_label(self, label_id: str) -> None:
        url = f"{self.base_url}/labels/{label_id}"
        self._make_request('delete', url)
        print("Label deleted successfully.")

    def manage_emails(self, emails: List[Dict[str, Any]], action: str) -> List[Dict[str, Any]]:
        results = []
        for email in emails:
            if action == "send":
                results.append(self.send_email(email))
            elif action == "fetch":
                results.append(self.fetch_email(email['id']))
            elif action == "delete":
                self.delete_email(email['id'])
        return results
    

