"""Automated tests for the Smart Reader. Run: /opt/anaconda3/bin/python3 test_smart_reader.py"""

from bs4 import BeautifulSoup

from phase2 import add_contact, decode_cloudflare, extract_contacts, is_fake_email, phone_key, unhide_text

# A fake web page (invented company) that contains every tricky case
TEST_PAGE = """
<html><body>
  <a href="mailto:hello@sanddune-logistics.ae">Email us</a>
  <p>Write to info [at] sanddune-logistics [dot] ae or hr(at)sanddune-logistics(dot)ae</p>
  <p>Sales: <span class="__cf_email__" data-cfemail="4231232e27310231232c2626372c276f2e2d252b31362b21316c2327">[email protected]</span></p>
  <p>Form example: you@example.com</p>
  <img src="logo@2x.png" alt="logo@2x.png">
  <p>Meet us at Dubai Marina</p>
  <a href="tel:+97141234567">Call</a>
  <p>Office: 04 123 4567 | Mobile: 050 987 6543 | Toll-free: 800 4888</p>
  <p>Price: 800 AED, 250 trucks, founded 2009</p>
</body></html>
"""

passed = 0
total = 0


def check(name, actual, expected):
    """Compare what we got with what we expected, and report it."""
    global passed, total
    total += 1
    if actual == expected:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name, "| expected", expected, "| got", actual)


# Test each helper on its own
check("[at] and [dot] are unhidden", unhide_text("info [at] firm [dot] com"), "info@firm.com")
check("(at) and (dot) are unhidden", unhide_text("hr(at)firm(dot)com"), "hr@firm.com")
check("plain 'at' is left alone", unhide_text("Meet us at Dubai"), "Meet us at Dubai")
check("Cloudflare code is decoded",
      decode_cloudflare("4231232e27310231232c2626372c276f2e2d252b31362b21316c2327"),
      "sales@sanddune-logistics.ae")
check("broken Cloudflare code gives None", decode_cloudflare("zz12"), None)
check("example.com is fake", is_fake_email("you@example.com"), True)
check("image name is fake", is_fake_email("logo@2x.png"), True)
check("real email is not fake", is_fake_email("info@sanddune-logistics.ae"), False)

# Test the whole page
soup = BeautifulSoup(TEST_PAGE, "html.parser")
emails = sorted({c["value"] for c in extract_contacts(soup, "test-page") if c["type"] == "email"})
check("page gives exactly the 4 real emails", emails, [
    "hello@sanddune-logistics.ae",
    "hr@sanddune-logistics.ae",
    "info@sanddune-logistics.ae",
    "sales@sanddune-logistics.ae",
])

# UAE phone tests
check("landline goes to standard form", phone_key("04 123 4567"), "97141234567")
check("00971 goes to standard form", phone_key("00971 4 123 4567"), "97141234567")
import re
from phase2 import PHONE_PATTERN
check("(+971) keeps both brackets", re.findall(PHONE_PATTERN, "Call (+971) 4 228 0000 now"), ["(+971) 4 228 0000"])
check("+971 stays the same", phone_key("+971 4 123 4567"), "97141234567")

all_contacts = []
for contact in extract_contacts(soup, "test-page"):
    add_contact(all_contacts, contact)
phones = sorted(phone_key(c["value"]) for c in all_contacts if c["type"] == "phone")
check("page gives 3 phones, duplicate merged, no fake numbers", phones,
      ["97141234567", "971509876543", "9718004888"])
office = [c for c in all_contacts if phone_key(c["value"]) == "97141234567"][0]
check("linked copy of the office number wins", office["confidence"], "Linked")

# Link-finding tests
from phase2 import find_useful_links, PAGE_TYPES, same_site
check("port number does not make a different site",
      same_site("http://www.sanddune.ae:80/sitemap.xml", "https://sanddune.ae/"), True)
NAV_PAGE = """
<a href="/contact-us">Contact Us</a>
<a href="/board-members">Board Members</a>
<a href="/news/123">Company launches new group to support growth of the sector</a>
<a href="https://www.sanddune.ae">About</a>
"""
links = find_useful_links(BeautifulSoup(NAV_PAGE, "html.parser"), "https://www.sanddune.ae/en/", list(PAGE_TYPES))
check("menu links found, headline and root skipped, contact first", [url for url, page_type in links],
      ["https://www.sanddune.ae/contact-us", "https://www.sanddune.ae/board-members"])

# Crawl tests with a fake internet (no real websites are contacted)
import phase2

# Each address -> (page HTML, address we end up at after redirects)
FAKE_INTERNET = {
    "https://www.sanddune.ae/": (
        '<a href="/contact">Contact</a> <a href="/team">Team</a> '
        '<a href="/careers">Careers</a> <a href="/jobs">Jobs</a>',
        "https://www.sanddune.ae/"),
    "https://www.sanddune.ae/contact": ('<a href="mailto:hello@sanddune.ae">Mail</a>', "https://www.sanddune.ae/contact"),
    "https://www.sanddune.ae/team": ('<a href="mailto:boss@other-firm.com">Mail</a>', "https://other-firm.com/"),  # leaves the site
    "https://www.sanddune.ae/careers": ("<p>Join us</p>", "https://www.sanddune.ae/careers"),
    "https://www.sanddune.ae/jobs": ("<p>Join us</p>", "https://www.sanddune.ae/careers"),  # same page again
    "https://www.sanddune.ae/gold-team": ("<p>Our gold sponsors</p>", "https://www.sanddune.ae/gold-team"),
    "https://www.sanddune.ae/en/leadership": ('<a href="tel:+97143330000">Call</a>', "https://www.sanddune.ae/en/leadership"),
}

# Plain-text files such as sitemaps. The first one is an index that points to the others.
FAKE_FILES = {
    "https://www.sanddune.ae/sitemap.xml": """<sitemapindex>
        <sitemap><loc>https://www.sanddune.ae/post-sitemap.xml</loc></sitemap>
        <sitemap><loc>https://www.sanddune.ae/page-sitemap.xml</loc></sitemap>
    </sitemapindex>""",
    "https://www.sanddune.ae/page-sitemap.xml": """<urlset>
        <url><loc>https://www.sanddune.ae/contact</loc></url>
        <url><loc>https://www.sanddune.ae/en/leadership</loc></url>
        <url><loc>https://www.sanddune.ae/team/2024/dubai/office/ahmed</loc></url>
        <url><loc>https://www.sanddune.ae/how-to-contact-our-team-for-any-question</loc></url>
        <url><loc>https://www.sanddune.ae/contact-brochure.pdf</loc></url>
        <url><loc>https://other-firm.com/contact</loc></url>
        <url><loc>https://www.sanddune.ae/_templates-restored/about</loc></url>
        <url><loc>https://www.sanddune.ae/careers-OLD</loc></url>
        <url><loc>https://www.sanddune.ae/gold-team</loc></url>
    </urlset>""",
    "https://www.sanddune.ae/post-sitemap.xml": "<urlset><url><loc>https://www.sanddune.ae/news/hello</loc></url></urlset>",
}


def fake_fetch(url):
    """Pretend to download a page, using FAKE_INTERNET instead of the real web."""
    html, final_url = FAKE_INTERNET[url]
    return BeautifulSoup(html, "html.parser"), final_url


def fake_fetch_text(url):
    """Pretend to download a text file. Unknown addresses fail, like a missing file."""
    return FAKE_FILES.get(url)


def no_rules(homepage):
    """Pretend the site has an empty robots.txt (everything allowed)."""
    rules = phase2.RobotFileParser()
    rules.parse([])
    return rules


# Swap the real internet parts for the fake ones
phase2.fetch_page = fake_fetch
phase2.fetch_text = fake_fetch_text
phase2.load_robot_rules = no_rules
phase2.DELAY_SECONDS = 0

result = phase2.crawl_company("https://www.sanddune.ae/", list(PAGE_TYPES), 10)
emails = [c["value"] for c in result["contacts"] if c["type"] == "email"]
quality = result["data_quality"]
check("contacts from another website are not used", emails, ["hello@sanddune.ae"])
check("off-site redirect is reported", quality["pages_left_site"], ["https://www.sanddune.ae/team -> https://other-firm.com/"])
check("a page reached twice is read once", quality["pages_read"].count("https://www.sanddune.ae/careers"), 1)


# Sitemap tests
sitemap_links = [url for url, page_type in phase2.find_sitemap_links(
    "https://www.sanddune.ae/", no_rules(""), list(PAGE_TYPES))]
check("sitemap: only useful pages kept (no deep, headline, PDF, junk or other-site links)", sitemap_links,
      ["https://www.sanddune.ae/contact", "https://www.sanddune.ae/gold-team", "https://www.sanddune.ae/en/leadership"])
check("sitemap pages missing from the menu are found", quality["found_only_in_sitemap"],
      ["https://www.sanddune.ae/gold-team", "https://www.sanddune.ae/en/leadership"])
phones = [phone_key(c["value"]) for c in result["contacts"] if c["type"] == "phone"]
check("contact from the sitemap-only page is collected", phones, ["97143330000"])
FAKE_FILES.clear()
check("no sitemap: crawl still works", len(phase2.crawl_company("https://www.sanddune.ae/", list(PAGE_TYPES), 10)["contacts"]), 1)

print(f"\n{passed} of {total} tests passed")
