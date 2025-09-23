import requests
from urllib.parse import urlencode
from typing import Dict, Any, List, Optional

class GoogleCalendarManager:
    def __init__(self, client_id: str, client_secret: str, refresh_token: str) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.token_uri = "https://oauth2.googleapis.com/token"
        self.base_url = "https://www.googleapis.com/calendar/v3"
        self.access_token = self._get_access_token()

    def _get_access_token(self) -> Optional[str]:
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

    def _make_request(self, method: str, url: str, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        response = requests.request(method, url, headers=headers, json=data)

        if response.status_code == 204:  # No Content
            return {"message": "Event deleted successfully"}
        response.raise_for_status()
        return response.json()

    def list_calendars(self) -> List[Dict[str, Any]]:
        # List all calendars
        url = f"{self.base_url}/users/me/calendarList"
        return self._make_request('get', url).get('items', [])

    def list_events(self, calendar_id: str = 'primary', time_min: str = None, time_max: str = None) -> List[Dict[str, Any]]:
        # List all events from a specified calendar with optional time filtering
        url = f"{self.base_url}/calendars/{calendar_id}/events"
        params = {}
        if time_min:
            params['timeMin'] = time_min
        if time_max:
            params['timeMax'] = time_max
        if params:
            url += '?' + urlencode(params)
        return self._make_request('get', url).get('items', [])

    def create_event(self, calendar_id: str = 'primary', event_data: Dict[str, Any] = {}, send_updates = None) -> Dict[str, Any]:
        # Create an event in the specified calendar
        url = f"{self.base_url}/calendars/{calendar_id}/events?conferenceDataVersion=1&sendUpdates={send_updates}"
        return self._make_request('post', url, data=event_data)

    def update_event(self, event_id: str, updated_data: Dict[str, Any], calendar_id: str = 'primary') -> Dict[str, Any]:
        # Update an existing event
        url = f"{self.base_url}/calendars/{calendar_id}/events/{event_id}"
        return self._make_request('patch', url, data=updated_data)

    def delete_event(self, event_id: str, calendar_id: str = 'primary') -> Dict[str, Any]:
        # Delete an event from a calendar
        url = f"{self.base_url}/calendars/{calendar_id}/events/{event_id}"
        return self._make_request('delete', url)
    
    def check_availability(self, time_min: str, time_max: str, calendar_id: str = 'primary') -> Dict[str, Any]:
        url = f"{self.base_url}/freeBusy"
        body = {
            "timeMin": time_min,
            "timeMax": time_max,
            "timeZone": "UTC",
            "items": [{"id": calendar_id}]
        }
        return self._make_request('post', url, data=body)