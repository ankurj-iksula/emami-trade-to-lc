"""Module: mailbox / Microsoft Graph mail adapter.
Reads new emails and their attachments from the one shared trade mailbox and sends mail from it.
Uses an app-only token; Exchange restricts the app to this mailbox (application access policy or
RBAC for Applications), so the code never reaches any other mailbox.
Scope: SOW steps 1-5 (mail intake), D17 (outbound email)
"""

import base64
import time
from datetime import datetime

import httpx

from apps.core.errors import UpstreamFailed
from apps.mailbox.messages import MailFile, MailMessage, OutgoingMail

# Graph API root.
GRAPH_ROOT = "https://graph.microsoft.com/v1.0"
# App-only scope for Graph.
GRAPH_SCOPE = ["https://graph.microsoft.com/.default"]
# Emails read per call.
PAGE_SIZE = 50
# Fields read for each email.
MESSAGE_FIELDS = "id,conversationId,from,subject,receivedDateTime,body,hasAttachments"
# Graph type name of a real file attachment (others are calendar items or links).
FILE_ATTACHMENT = "#microsoft.graph.fileAttachment"
# How often, and after how many seconds each time, a sent email is looked for in Sent Items.
SENT_TRIES, SENT_WAIT_SECONDS = 3, 2
# Graph accepts inline attachments up to about 3 MB in total per sendMail call.
SEND_LIMIT_BYTES = 3 * 1024 * 1024


class GraphMailClient:
    """Mail adapter for the shared mailbox in Emami's Microsoft 365 tenant."""

    def __init__(self, config: dict, timeout_seconds: int) -> None:
        """Purpose:  Prepare the token client and the HTTP client.
        Inputs:   config - tenant_id, client_id, client_secret, mailbox; timeout_seconds - per call.
        Output:   none.
        Errors:   none until the first call.
        Security: the client secret comes from Key Vault and is never logged (OWASP A09).
        Scope:    infra
        """
        # Imported here so local development does not need msal loaded.
        import msal  # noqa: PLC0415 - optional adapter dependency

        # App-only token client for Emami's tenant.
        self.tokens = msal.ConfidentialClientApplication(
            config["client_id"],
            authority=f"https://login.microsoftonline.com/{config['tenant_id']}",
            client_credential=config["client_secret"],
        )
        # Base path of the one mailbox this app may use.
        self.mailbox_root = f"{GRAPH_ROOT}/users/{config['mailbox']}"
        # HTTP client with a timeout and transport retries for connection errors.
        self.http = httpx.Client(timeout=timeout_seconds, transport=httpx.HTTPTransport(retries=3))

    def headers(self) -> dict:
        """Purpose:  Build request headers with a fresh access token.
        Inputs:   none.
        Output:   headers for a Graph call.
        Errors:   UpstreamFailed when Entra ID refuses the token request.
        Security: token kept in memory only, never logged.
        Scope:    infra
        """
        # msal caches the token until it expires.
        result = self.tokens.acquire_token_for_client(scopes=GRAPH_SCOPE)
        # A missing token means the app registration or secret is wrong.
        if "access_token" not in result:
            # Error code only; the description can contain tenant details.
            raise UpstreamFailed(code="GRAPH_TOKEN_FAILED", message="Mailbox sign-in failed.")
        # Plain text bodies keep extraction simple.
        return {
            "Authorization": f"Bearer {result['access_token']}",
            "Prefer": 'outlook.body-content-type="text"',
        }

    def get_json(self, url: str, params: dict | None = None) -> dict:
        """Purpose:  Call Graph with GET and return the JSON answer.
        Inputs:   url - full Graph URL; params - query parameters.
        Output:   the decoded JSON.
        Errors:   UpstreamFailed on any HTTP or network error.
        Security: OWASP A10 - errors stop the step; nothing is half-saved.
        Scope:    infra
        """
        try:
            # One call with the current token.
            response = self.http.get(url, params=params, headers=self.headers())
            # Non-2xx answers become errors.
            response.raise_for_status()
        except httpx.HTTPError as error:  # failure path
            # One typed error for the caller.
            raise UpstreamFailed(
                code="GRAPH_READ_FAILED", message="The mailbox could not be read."
            ) from error
        # Decoded answer.
        return response.json()

    def fetch_since(self, since: datetime) -> list[MailMessage]:
        """Purpose:  Read emails received after a time, oldest first, with their files.
        Inputs:   since - time of the newest email already stored.
        Output:   list of messages (at most one page; the next poll reads the rest).
        Errors:   UpstreamFailed when Graph fails.
        Security: only the configured mailbox is addressed.
        Scope:    SOW steps 1-5
        """
        # Inbox filter: newer than the last stored email, oldest first.
        params = {
            "$filter": f"receivedDateTime gt {since.strftime('%Y-%m-%dT%H:%M:%SZ')}",
            "$orderby": "receivedDateTime asc",
            "$top": PAGE_SIZE,
            "$select": MESSAGE_FIELDS,
        }
        # One page of emails.
        items = self.get_json(f"{self.mailbox_root}/mailFolders/inbox/messages", params).get("value", [])
        # Convert each one, reading files only when Graph says there are any.
        return [self.to_message(item) for item in items]

    def to_message(self, item: dict) -> MailMessage:
        """Purpose:  Convert one Graph email into a MailMessage.
        Inputs:   item - one email from the Graph answer.
        Output:   the message with its files.
        Errors:   UpstreamFailed when reading its attachments fails.
        Security: none.
        Scope:    SOW steps 1-5
        """
        # Files only when the email has any.
        files = self.files_of(item["id"]) if item.get("hasAttachments") else ()
        # Field-by-field copy.
        return MailMessage(
            message_id=item["id"],
            conversation_id=item.get("conversationId", ""),
            sender=item.get("from", {}).get("emailAddress", {}).get("address", ""),
            subject=item.get("subject") or "",
            received_at=datetime.fromisoformat(item["receivedDateTime"].replace("Z", "+00:00")),
            body_text=item.get("body", {}).get("content", ""),
            files=files,
        )

    def files_of(self, message_id: str) -> tuple[MailFile, ...]:
        """Purpose:  Read the file attachments of one email.
        Inputs:   message_id - Graph id of the email.
        Output:   the files; calendar items and links are skipped.
        Errors:   UpstreamFailed when Graph fails.
        Security: none.
        Scope:    SOW steps 1-5
        """
        # All attachments of the email.
        items = self.get_json(f"{self.mailbox_root}/messages/{message_id}/attachments").get("value", [])
        # Keep real files only and decode their content.
        return tuple(
            MailFile(item["name"], item.get("contentType", ""), base64.b64decode(item["contentBytes"]))
            for item in items
            if item.get("@odata.type") == FILE_ATTACHMENT
        )

    def thread_of(self, subject: str) -> str:
        """Purpose:  The conversation id of an email that was just sent, so its reply is matched by thread.
        Inputs:   subject - the subject it was sent with.
        Output:   the id, or "" when Sent Items does not show the email yet or cannot be read; a reply is
                  then matched by the reference in its subject.
        Errors:   none; the email is sent already, so a failure here is never a failed send.
        Security: OWASP A03 - quotes in the subject are escaped; needs the read right only.
        Scope:    default Q-S4-A04-1
        """
        # Sent Items of the one mailbox, by the whole subject.
        url = f"{self.mailbox_root}/mailFolders/sentitems/messages"
        # A quote inside a Graph text is written twice.
        wanted = subject.replace("'", "''")
        # One message, its thread only.
        params = {"$filter": f"subject eq '{wanted}'", "$top": 1, "$select": "conversationId"}
        # The copy appears a moment after sending.
        for _try in range(SENT_TRIES):
            # Give Exchange a moment.
            time.sleep(SENT_WAIT_SECONDS)
            try:
                # The sent copy, when it is there.
                found = self.get_json(url, params).get("value", [])
            except UpstreamFailed:  # failure path
                # Not readable now.
                found = []
            # Found.
            if found:
                # Its thread.
                return found[0].get("conversationId", "")
        # Not known.
        return ""

    def send(self, mail: OutgoingMail) -> str:
        """Purpose:  Send one email from the shared mailbox and keep it in Sent Items.
        Inputs:   mail - recipients, subject, body and files.
        Output:   the conversation id of the sent email, see thread_of.
        Errors:   UpstreamFailed when the files are too large or Graph refuses.
        Security: recipients come from master data only (checked by the caller).
        Scope:    D17 (outbound email)
        """
        # Graph's inline attachment limit.
        if sum(len(item.content) for item in mail.files) > SEND_LIMIT_BYTES:
            # The user downloads the pack instead.
            raise UpstreamFailed(
                code="MAIL_TOO_LARGE", message="The files are too large to email; download them."
            )
        try:
            # One sendMail call.
            response = self.http.post(
                f"{self.mailbox_root}/sendMail", json=graph_payload(mail), headers=self.headers()
            )
            # Non-2xx answers become errors.
            response.raise_for_status()
        except httpx.HTTPError as error:  # failure path
            # One typed error for the caller.
            raise UpstreamFailed(code="GRAPH_SEND_FAILED", message="The email could not be sent.") from error
        # Its thread.
        return self.thread_of(mail.subject)


def graph_payload(mail: OutgoingMail) -> dict:
    """Purpose:  Build the Graph sendMail body for one email.
    Inputs:   mail - recipients, subject, body and files.
    Output:   the JSON body Graph expects.
    Errors:   none.
    Security: none.
    Scope:    D17 (outbound email)
    """
    # Each file as a base64 attachment.
    attachments = [
        {
            "@odata.type": FILE_ATTACHMENT,
            "name": item.name,
            "contentBytes": base64.b64encode(item.content).decode(),
        }
        for item in mail.files
    ]
    # Message plus "keep a copy in Sent Items".
    return {
        "message": {
            "subject": mail.subject,
            "body": {"contentType": "Text", "content": mail.body_text},
            "toRecipients": [{"emailAddress": {"address": address}} for address in mail.to],
            "attachments": attachments,
        },
        "saveToSentItems": True,
    }
