import re
import time
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "LeadScoutLearningBot/0.1"}
EMAIL_PATTERN = r"[\w.+-]+@[\w-]+\.[\w.-]+"
PHONE_PATTERN = r"\(?\+\d[\d\s().-]{7,}\d"   # also keeps a "(" before +971
UAE_PHONE_PATTERNS = [
    r"\b0[234679][\s-]?\d{3}[\s-]?\d{4}\b",   # landline: 04 123 4567
    r"\b05\d[\s-]?\d{3}[\s-]?\d{4}\b",        # mobile: 050 123 4567
    r"\b800[\s-]?\d{4,7}\b",                  # toll-free: 800 4888
    r"\b600[\s-]?\d{2}[\s-]?\d{4}\b",         # shared-cost: 600 52 2222
    r"\b00971[\d\s-]{8,13}\d",                # international with 00
]
# Page types in priority order: earlier types are read first
PAGE_TYPES = {
    "contact": ["contact", "reach", "support", "get-in-touch"],
    "team": ["team", "leadership", "people", "board", "management"],
    "about": ["about", "who-we-are"],
    "careers": ["career", "jobs"],
}
DEFAULT_PAGES = 5      # used when the user just presses Enter
LIMIT_PAGES = 10       # hard ceiling, to stay polite to websites
DELAY_SECONDS = 1.5    # polite pause between page requests
MAX_LABEL_WORDS = 5    # longer link texts are headlines, not menu items

# Smart Reader settings
AT_PATTERN = r"\s*[\[\(\{]\s*at\s*[\]\)\}]\s*"     # matches [at], (at), { at }
DOT_PATTERN = r"\s*[\[\(\{]\s*dot\s*[\]\)\}]\s*"   # matches [dot], (dot), { dot }
FAKE_DOMAINS = ["example.com", "domain.com", "email.com", "yourdomain.com", "yourcompany.com"]
FILE_ENDINGS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")


def fetch_page(url):
    """Download one page. Return (parsed page, final address after redirects).
    The parsed page is None if the download fails."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
    except requests.RequestException as error:
        print("  Failed:", url, "-", type(error).__name__)
        return None, url
    if response.status_code != 200:
        print("  Failed:", url, "- status", response.status_code)
        return None, url
    return BeautifulSoup(response.text, "html.parser"), response.url


def load_robot_rules(homepage):
    """Read the site's robots.txt once, so we know which pages we may visit."""
    rules = RobotFileParser()
    try:
        response = requests.get(urljoin(homepage, "/robots.txt"), headers=HEADERS, timeout=10)
    except requests.RequestException:
        response = None
    if response is not None and response.status_code == 200:
        rules.parse(response.text.splitlines())
    else:
        rules.parse([])  # no robots.txt file means no rules
    return rules


def same_site(url_a, url_b):
    """True if both links belong to the same website (www. is ignored)."""
    domain_a = urlparse(url_a).netloc.lower().removeprefix("www.")
    domain_b = urlparse(url_b).netloc.lower().removeprefix("www.")
    return domain_a == domain_b


def page_type_of(label):
    """Return the first page type whose keywords appear in the label, or None."""
    for page_type, keywords in PAGE_TYPES.items():
        if any(word in label for word in keywords):
            return page_type
    return None


def find_useful_links(soup, homepage, wanted_types):
    """Return same-site links of the wanted types, most important type first."""
    useful = []
    for link in soup.find_all("a", href=True):
        full_url = urljoin(homepage, link["href"]).split("#")[0]
        if not same_site(full_url, homepage):
            continue
        if full_url.rstrip("/") == homepage.rstrip("/"):
            continue
        if urlparse(full_url).path in ("", "/"):
            continue  # the site's root is the homepage again
        link_text = link.get_text(" ").split()
        if len(link_text) > MAX_LABEL_WORDS:
            link_text = []  # a long headline: trust only the address
        label = (full_url + " " + " ".join(link_text)).lower()
        page_type = page_type_of(label)
        if page_type in wanted_types and full_url not in [u for u, t in useful]:
            useful.append((full_url, page_type))

    # Sort by the priority order of PAGE_TYPES (contact first, careers last)
    priority = list(PAGE_TYPES)
    useful.sort(key=lambda pair: priority.index(pair[1]))
    return [url for url, page_type in useful]


def unhide_text(text):
    """Turn 'info [at] company [dot] com' into 'info@company.com'."""
    text = re.sub(AT_PATTERN, "@", text, flags=re.IGNORECASE)
    text = re.sub(DOT_PATTERN, ".", text, flags=re.IGNORECASE)
    return text


def decode_cloudflare(hex_code):
    """Decode a Cloudflare-protected email. The first byte is the key for the rest."""
    try:
        key = int(hex_code[:2], 16)
        letters = []
        for i in range(2, len(hex_code), 2):
            letters.append(chr(int(hex_code[i:i + 2], 16) ^ key))
        return "".join(letters)
    except ValueError:
        return None  # broken code: skip it instead of guessing


def is_fake_email(email):
    """True for demo addresses, image file names and error-tracker noise."""
    email = email.lower()
    domain = email.split("@")[-1]
    if email.endswith(FILE_ENDINGS):
        return True
    if domain in FAKE_DOMAINS:
        return True
    if "sentry" in domain or "wixpress" in domain:
        return True
    return False


def extract_contacts(soup, source_url):
    """Return every email and phone on one page, each tagged with its source."""
    found = []

    # Cloudflare-protected emails: decode the hidden code
    for tag in soup.find_all(attrs={"data-cfemail": True}):
        email = decode_cloudflare(tag["data-cfemail"])
        if email and "@" in email:
            found.append({"value": email, "type": "email", "confidence": "Decoded", "source": source_url})
    for link in soup.find_all("a", href=True):
        if "/cdn-cgi/l/email-protection#" in link["href"]:
            email = decode_cloudflare(link["href"].split("#")[-1])
            if email and "@" in email:
                found.append({"value": email, "type": "email", "confidence": "Decoded", "source": source_url})

    # Linked contacts: clickable mailto: and tel: links
    for link in soup.find_all("a", href=True):
        href = link["href"]
        if href.startswith("mailto:"):
            email = href.replace("mailto:", "").split("?")[0].strip()
            found.append({"value": email, "type": "email", "confidence": "Linked", "source": source_url})
        elif href.startswith("tel:"):
            phone = href.replace("tel:", "").strip()
            found.append({"value": phone, "type": "phone", "confidence": "Linked", "source": source_url})

    # Mentioned contacts: only written in the page text
    page_text = unhide_text(soup.get_text(" "))
    for email in re.findall(EMAIL_PATTERN, page_text):
        found.append({"value": email.rstrip("."), "type": "email", "confidence": "Mentioned", "source": source_url})
    for pattern in [PHONE_PATTERN] + UAE_PHONE_PATTERNS:
        for phone in re.findall(pattern, page_text):
            found.append({"value": phone.strip(), "type": "phone", "confidence": "Mentioned", "source": source_url})

    # Remove fake emails before anything reaches the Lead Card
    return [c for c in found if not (c["type"] == "email" and is_fake_email(c["value"]))]


def phone_key(phone):
    """Write any UAE number in one standard form, so duplicates can be spotted."""
    digits = re.sub(r"\D", "", phone)           # keep digits only
    if digits.startswith("00"):
        return digits[2:]                       # 00971... -> 971...
    if digits.startswith("0"):
        return "971" + digits[1:]               # 04 123 4567 -> 9714 1234567
    if digits.startswith(("800", "600")) and len(digits) <= 10:
        return "971" + digits                   # 800 4888 -> 9718004888
    return digits                               # already international


def contact_key(contact):
    """A comparison key: lowercase for emails, standard form for phones."""
    if contact["type"] == "email":
        return contact["value"].lower()
    return phone_key(contact["value"])


def add_contact(all_contacts, new):
    """Add a contact unless we already have it. Linked beats Mentioned."""
    for old in all_contacts:
        if contact_key(old) == contact_key(new):
            if old["confidence"] != "Linked" and new["confidence"] == "Linked":
                old["confidence"] = "Linked"
                old["source"] = new["source"]
            return
    all_contacts.append(new)


def crawl_company(homepage, wanted_types, max_pages):
    """Visit the homepage and a few useful pages. Collect contacts with sources."""
    start_time = time.time()
    rules = load_robot_rules(homepage)
    all_contacts = []
    pages_read = []
    pages_failed = []
    pages_skipped = []
    pages_left_site = []

    # Step 1: Read the homepage
    if not rules.can_fetch(HEADERS["User-Agent"], homepage):
        pages_skipped.append(homepage)
        useful_links = []
    else:
        home_soup, final_home = fetch_page(homepage)
        if home_soup is None:
            pages_failed.append(homepage)
            useful_links = []
        else:
            # The site may have sent us to a new address: use that from now on
            if not same_site(final_home, homepage):
                print("  Redirected to", final_home)
                rules = load_robot_rules(final_home)
            homepage = final_home
            pages_read.append(homepage)
            for contact in extract_contacts(home_soup, homepage):
                add_contact(all_contacts, contact)
            useful_links = find_useful_links(home_soup, homepage, wanted_types)

    # Step 2: Read the useful pages, politely and within the page limit
    for url in useful_links[: max_pages - 1]:
        if not rules.can_fetch(HEADERS["User-Agent"], url):
            pages_skipped.append(url)
            continue
        time.sleep(DELAY_SECONDS)
        soup, final_url = fetch_page(url)
        if soup is None:
            pages_failed.append(url)
            continue
        if not same_site(final_url, homepage):
            pages_left_site.append(url + " -> " + final_url)
            continue  # redirected to another website: not this company's data
        if final_url.rstrip("/") in [p.rstrip("/") for p in pages_read]:
            continue  # redirected to a page we already read
        url = final_url
        pages_read.append(url)
        for contact in extract_contacts(soup, url):
            add_contact(all_contacts, contact)

    return {
        "contacts": all_contacts,
        "data_quality": {
            "pages_read": pages_read,
            "pages_failed": pages_failed,
            "pages_skipped_by_robots": pages_skipped,
            "pages_left_site": pages_left_site,
            "seconds_taken": round(time.time() - start_time, 1),
        },
    }


def main():
    """Ask the user for a homepage and options, then print the Lead Card parts."""
    homepage = input("Enter a company homepage: ").strip()
    if not homepage.startswith("http"):
        homepage = "https://" + homepage

    print("Page types:", ", ".join(PAGE_TYPES))
    type_answer = input("Which do you want? (comma separated, Enter for all): ").lower()
    wanted_types = [t.strip() for t in type_answer.split(",") if t.strip() in PAGE_TYPES]
    if not wanted_types:
        wanted_types = list(PAGE_TYPES)

    pages_answer = input(f"How many pages at most? (1-{LIMIT_PAGES}, Enter for {DEFAULT_PAGES}): ").strip()
    max_pages = int(pages_answer) if pages_answer.isdigit() else DEFAULT_PAGES
    max_pages = max(1, min(max_pages, LIMIT_PAGES))

    print("Reading", wanted_types, "with up to", max_pages, "pages...")
    result = crawl_company(homepage, wanted_types, max_pages)

    print("\nCONTACTS")
    if not result["contacts"]:
        print("  Not found on website")
    for contact in result["contacts"]:
        print(f"  {contact['type']:<6} {contact['value']:<35} {contact['confidence']:<10} {contact['source']}")

    print("\nDATA QUALITY")
    for key, value in result["data_quality"].items():
        print(" ", key, ":", value)


# Run main() only when this file is started directly, not when tests import it
if __name__ == "__main__":
    main()
