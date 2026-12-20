import os
from dotenv import load_dotenv
from notion_client import Client

load_dotenv()

notion = Client(auth=os.getenv("NOTION_TOKEN"))

# Paste the 32-character Page ID from Step 1 here:
PARENT_PAGE_ID = "3a0dda74c99980549e6fd25d4b1e99f8"

db = notion.databases.create(
    parent={"type": "page_id", "page_id": PARENT_PAGE_ID},
    title=[{"type": "text", "text": {"content": "Email Hub"}}],
    properties={
        "Subject": {"title": {}},
        "Sender": {"rich_text": {}},
        "Priority": {
            "select": {
                "options": [
                    {"name": "Urgent", "color": "red"},
                    {"name": "VIP", "color": "purple"},
                    {"name": "Medium", "color": "yellow"},
                    {"name": "Low", "color": "gray"},
                ]
            }
        },
        "Status": {
            "select": {
                "options": [
                    {"name": "Unread", "color": "blue"},
                    {"name": "Drafted", "color": "yellow"},
                    {"name": "Sent", "color": "green"},
                    {"name": "Snoozed", "color": "orange"},
                    {"name": "Ignored", "color": "gray"},
                ]
            }
        },
        "Summary": {"rich_text": {}},
        "Action": {"rich_text": {}},
        "Thread ID": {"rich_text": {}},
        "Message ID": {"rich_text": {}},
        "Follow-Up Due": {"date": {}},
    },
)

print("✅ Database created successfully!")
print("NOTION_DATABASE_ID=" + db["id"])
print("URL:", db["url"])