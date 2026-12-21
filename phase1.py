import re
import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "LeadScoutLearningBot/0.1"}
EMAIL_PATTERN = r"[\w.+-]+@[\w-]+\.[\w.-]+"
PHONE_PATTERN = r"\+\d[\d\s().-]{7,}\d"


def find_contacts(url):
    """Fetch one page and return its linked and mentioned emails and phones."""

    # Step 1: Fetch the page
    response = requests.get(url, headers=HEADERS, timeout=10)
    print("Status:", response.status_code)
    if response.status_code != 200:
        print("Could not read this page.")
        return None

    soup = BeautifulSoup(response.text, "html.parser")
    page_text = soup.get_text(" ")

    # Step 2: Linked contacts (clickable mailto: and tel: links)
    linked_emails = []
    linked_phones = []
    for link in soup.find_all("a", href=True):
        href = link["href"]
        if href.startswith("mailto:"):
            email = href.replace("mailto:", "").split("?")[0]
            if email not in linked_emails:
                linked_emails.append(email)
        elif href.startswith("tel:"):
            phone = href.replace("tel:", "")
            if phone not in linked_phones:
                linked_phones.append(phone)

    # Step 3: Mentioned contacts (only appear in the page text)
    mentioned_emails = []
    for email in re.findall(EMAIL_PATTERN, page_text):
        if email not in linked_emails and email not in mentioned_emails:
            mentioned_emails.append(email)

    mentioned_phones = []
    for phone in re.findall(PHONE_PATTERN, page_text):
        phone = phone.strip()
        if phone not in linked_phones and phone not in mentioned_phones:
            mentioned_phones.append(phone)

    return {
        "linked_emails": linked_emails,
        "mentioned_emails": mentioned_emails,
        "linked_phones": linked_phones,
        "mentioned_phones": mentioned_phones,
    }


url = input("Enter a company page URL: ")
contacts = find_contacts(url)

if contacts:
    for kind, values in contacts.items():
        print(kind, ":", values)


python3 -m pip install requests beautifulsoup4