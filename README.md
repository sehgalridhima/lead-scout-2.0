# Lead Scout 2.0

**Know who to contact at a company, with proof for every contact.**

Lead Scout reads a company's own website and returns its published contact details. Every contact comes with the page it was found on. Nothing is guessed or invented. If the tool can't find a contact, it says **"Not found on website"**.

This is a from-scratch Python rebuild of my earlier [Lead Scout](https://github.com/sehgalridhima/lead-scout) (Next.js). The goal is a tool reliable enough for real sales work, not a demo.

> **Status:** Phase 2 of 6 (crawling + Smart Reader) is done. AI summaries, bulk lists, a web UI and a full evaluation come next (see the roadmap).

---

## What it does

Give it a homepage, for example `mozilla.org`. Lead Scout then:

1. **Reads `robots.txt`** and only visits pages the site allows.
2. **Finds the useful pages itself**: Contact, Team, About and Careers, read in that priority order. You choose which types and how many pages (default 5, maximum 10).
3. **Pulls out emails and phones**, each labelled with how it was found:
   - **Linked**: a clickable `mailto:` or `tel:` link (strongest)
   - **Mentioned**: written in the page text
   - **Decoded**: unlocked from Cloudflare email protection
4. **Reports data quality**: pages read, failed, blocked by robots.txt, or redirected to another website, plus the time taken.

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
  seconds_taken : 14.7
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
# 19 of 19 tests passed
```

The tests use a **mocked "fake internet"**, so no real website is contacted. They cover hidden and fake emails, UAE phone formats, duplicate merging, link priority, and off-site redirects.

## What real websites taught me

These four bugs were missed by my first tests and found by trying real sites. Each now has its own test:

- **Dubai Chamber of Commerce** redirects to a new domain, so every link looked "foreign". Fixed by tracking the final address.
- **News headlines** were mistaken for Contact and Team pages. Fixed by ignoring long link text.
- An **"About" link pointed back to the homepage**. Fixed by skipping the site root.
- **A link redirected to a different company's website**, and its contacts would have been credited to the wrong company. Fixed by blocking off-site redirects and reporting them.

## Roadmap

| Phase | What | Status |
|---|---|---|
| 1 | Read one page: linked vs mentioned contacts | Done |
| 2 | Crawl useful pages, Smart Reader, tests | Done (sitemap.xml next) |
| 3 | Bulk: a CSV of companies, retries, safe failures | Next |
| 4 | AI company summary + outreach draft, quote-checked | Planned |
| 5 | Web app (Streamlit) on Railway | Planned |
| 6 | Evaluation on 20 sites incl. Dubai: precision, recall, hallucination rate, comparison with a general AI assistant | Planned |

## How this was built

I own the product decisions, the testing on real websites and the debugging direction. The code was written with an AI pair-programmer (Claude), and I studied and can explain every function.
