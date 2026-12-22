# Lead Scout 2.0

**Know who to contact at a company, with proof for every contact.**

Lead Scout reads a company's own website and returns its published contact details. Every contact comes with the page it was found on. Nothing is guessed or invented. If the tool can't find a contact, it says **"Not found on website"**.

This is a from-scratch Python rebuild of my earlier [Lead Scout](https://github.com/sehgalridhima/lead-scout) (Next.js). The goal is a tool reliable enough for real sales work, not a demo.

> **Status:** Phase 2 of 6 (crawling, sitemap reading and the Smart Reader) is done. AI summaries, bulk lists, a web UI and a full evaluation come next (see the roadmap).

---

## What it does

Give it a homepage, for example `mozilla.org`. Lead Scout then:

1. **Reads `robots.txt`** and only visits pages the site allows.
2. **Finds the useful pages itself**: Contact, Team, About and Careers, read in that priority order. You choose which types and how many pages (default 5, maximum 10).
3. **Reads the sitemap** (`sitemap.xml`, or the address given in `robots.txt`) to find pages the menu doesn't show. Deep article pages, long headline-style addresses, files and leftover pages (`template`, `old`, `test`, ...) are skipped. At most 4 sitemap files are opened per company.
4. **Pulls out emails and phones**, each labelled with how it was found:
   - **Linked**: a clickable `mailto:` or `tel:` link (strongest)
   - **Mentioned**: written in the page text
   - **Decoded**: unlocked from Cloudflare email protection
5. **Reports data quality**: pages read, failed, blocked by robots.txt, redirected to another website, and pages found only in the sitemap, plus the time taken.

Example output:

```
CONTACTS
  email  customercare@dubaichamber.com       Decoded    https://www.dubaichambercommerce.com/en/
  phone  (+971) 800 242 6237                 Mentioned  https://www.dubaichambercommerce.com/en/
  phone  (+971) 4 228 0000                   Mentioned  https://www.dubaichambercommerce.com/en/

DATA QUALITY
  pages_read : [...]
  pages_failed : []
  pages_skipped_by_robots : []
  pages_left_site : []
  found_only_in_sitemap : []
  seconds_taken : 21.2
```

## Smart Reader

| Challenge | How it's handled |
|---|---|
| `info [at] company [dot] com` | Only bracketed forms are unhidden, so "meet us at Dubai" is never turned into an email |
| Cloudflare-hidden emails | Decoded: the first byte is the key, XOR-ed with the rest |
| Fake emails (`logo@2x.png`, `you@example.com`, tracker noise) | Filtered out before they reach the results |
| UAE numbers (`04 …`, `050 …`, `800 …`, `600 …`, `00971 …`, `(+971) …`) | Strict patterns, plus one standard form so duplicates merge |
| Site redirects to a new domain | Follows the move and reloads that site's `robots.txt` |
| A link redirects to a *different* website | Takes nothing from it and reports it in `pages_left_site` |
| News headlines that contain "support" or "leadership" | Link text over 5 words is ignored |
| Pages missing from the menu | Found through the sitemap and listed in `found_only_in_sitemap` |
| Old or template pages left in the sitemap | Skipped by whole-word match, so "gold" or "holdings" stay safe |

## Design rules

1. **Facts come only from code.** Contacts are extracted by Python, never written by an AI.
2. **Every fact has a source page.**
3. **AI claims will need a verified quote** from the page (Phase 4).
4. **"Not found on website", never a guess.**

## Responsible by design

- It only collects **company-published** contacts. There is no scraping of personal profiles and no guessed addresses (UAE PDPL / EU GDPR).
- It respects `robots.txt`, keeps a page limit, pauses 1.5 s between requests and uses an honest User-Agent.
- **It never bypasses blocks.** A 403 or CAPTCHA is reported, not worked around.

## Run it

```bash
pip install -r requirements.txt
python phase2.py
```

## Tests

```bash
python test_smart_reader.py
# 24 of 24 tests passed
```

The tests use a **mocked "fake internet"**, so no real website is contacted. They cover hidden and fake emails, UAE phone formats, duplicate merging, link priority, off-site redirects, and sitemap reading (including sitemap indexes and junk pages).

## What real websites taught me

These bugs were missed by my first tests and found by trying real sites. Each now has its own test:

- **Dubai Chamber of Commerce** redirects to a new domain, so every link looked "foreign". Fixed by tracking the final address.
- **News headlines** were mistaken for Contact and Team pages. Fixed by ignoring long link text.
- An **"About" link pointed back to the homepage**. Fixed by skipping the site root.
- **A link redirected to a different company's website**, and its contacts would have been credited to the wrong company. Fixed by blocking off-site redirects and reporting them.
- **Dubai Chamber's `robots.txt`** gives its sitemap as `http://...com:80/sitemap.xml`. The `:80` port made it look like another website. Fixed by comparing host names, which ignore ports.
- **GEMS Education's sitemap** listed leftover pages (`_templates-restored/...`, `Careers-OLD`) that wasted the page limit. Fixed with a whole-word junk filter.
- **The sitemap found a "Contact our Admissions Team" page on GEMS that isn't in the menu.** It still gave no contacts (the page uses a form), and the tool honestly reports "Not found on website".

One limit was kept on purpose: Dubai Chamber splits its sitemap into 46 tiny files with one page each. Opening all of them would add about 70 seconds and put extra load on their server, so Lead Scout stops at 4 files.

## Roadmap

| Phase | What | Status |
|---|---|---|
| 1 | Read one page: linked vs mentioned contacts | Done |
| 2 | Crawl useful pages, sitemap, Smart Reader, tests | Done |
| 3 | Bulk: a CSV of companies, retries, safe failures | Next |
| 4 | AI company summary + outreach draft, quote-checked | Planned |
| 5 | Web app (Streamlit) on Railway | Planned |
| 6 | Evaluation on 20 sites incl. Dubai: precision, recall, hallucination rate, comparison with a general AI assistant | Planned |

## How this was built

I own the product decisions, the testing on real websites and the debugging direction. The code was written with an AI pair-programmer (Claude), and I studied and can explain every function.
