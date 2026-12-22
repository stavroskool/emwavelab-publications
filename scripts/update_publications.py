#!/usr/bin/env python3
import argparse
import html
import json
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_URL = "https://api.openalex.org/works"
CONTACT_EMAIL = "koulouridis@upatras.gr"
AUTHORS = [
    {
        "key": "koulouridis",
        "name": "Stavros Koulouridis",
        "openalex": "A5080284284",
        "orcid": "0000-0002-6102-7798",
    },
    {
        "key": "asimonis",
        "name": "Stylianos (Stelios) D. Asimonis",
        "openalex": "A5055356608",
        "orcid": "0000-0001-6296-7119",
    },
]
SELECT = (
    "id,doi,title,display_name,publication_year,publication_date,"
    "cited_by_count,type,primary_location,authorships"
)
EXCLUDED_TYPES = {"dissertation"}
TYPE_HASHTAGS = {
    "article": "#journal",
    "review": "#journal",
    "conference-paper": "#conference",
    "conference-abstract": "#conference",
    "preprint": "#preprint",
    "book-chapter": "#book-chapter",
    "book": "#book",
}
TYPE_LABELS = {
    "article": "Journal article",
    "review": "Review",
    "conference-paper": "Conference paper",
    "book-chapter": "Book chapter",
    "book": "Book",
    "preprint": "Preprint",
    "editorial": "Editorial",
    "letter": "Letter",
}


def fetch_author_works(author):
    works = []
    cursor = "*"
    while cursor:
        params = {
            "filter": f"author.id:{author['openalex']}",
            "per-page": "200",
            "cursor": cursor,
            "select": SELECT,
            "mailto": CONTACT_EMAIL,
        }
        request = urllib.request.Request(
            f"{API_URL}?{urllib.parse.urlencode(params)}",
            headers={"User-Agent": f"EMWaveLabPublications/1.0 (mailto:{CONTACT_EMAIL})"},
        )
        last_error = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    payload = json.load(response)
                break
            except Exception as error:
                last_error = error
                if attempt < 2:
                    time.sleep(2 ** attempt)
        else:
            raise RuntimeError(f"OpenAlex request failed for {author['name']}: {last_error}")
        batch = payload.get("results", [])
        works.extend(batch)
        cursor = payload.get("meta", {}).get("next_cursor")
        if not batch or cursor == params["cursor"]:
            break
    if not works:
        raise RuntimeError(f"No works returned for {author['name']}")
    return works


def normalize_doi(value):
    if not value:
        return ""
    return re.sub(r"^https?://(?:dx\.)?doi\.org/", "", value.strip().lower()).rstrip("/")


def publication(work, faculty_key):
    location = work.get("primary_location") or {}
    source = location.get("source") or {}
    work_type = work.get("type") or "other"
    return {
        "id": work.get("id"),
        "doi": work.get("doi"),
        "doiKey": normalize_doi(work.get("doi")),
        "title": work.get("title") or work.get("display_name") or "Untitled",
        "date": work.get("publication_date") or "",
        "year": work.get("publication_year") or "Undated",
        "citedBy": work.get("cited_by_count") or 0,
        "type": work_type,
        "typeLabel": TYPE_LABELS.get(work_type, work_type.replace("-", " ").capitalize()),
        "venue": source.get("display_name") or "",
        "url": work.get("doi") or work.get("id"),
        "authors": [
            (authorship.get("author") or {}).get("display_name")
            for authorship in work.get("authorships", [])
            if (authorship.get("author") or {}).get("display_name")
        ],
        "faculty": [faculty_key],
    }


def merge_publications(datasets):
    merged = {}
    for faculty_key, works in datasets.items():
        for work in works:
            if work.get("type") in EXCLUDED_TYPES:
                continue
            if not (work.get("title") or work.get("display_name")):
                continue
            item = publication(work, faculty_key)
            key = item["doiKey"] or item["id"]
            if key not in merged:
                merged[key] = item
                continue
            current = merged[key]
            current["faculty"] = sorted(set(current["faculty"] + [faculty_key]))
            current["citedBy"] = max(current["citedBy"], item["citedBy"])
            for field in ("date", "venue", "url", "doi"):
                if not current[field] and item[field]:
                    current[field] = item[field]
            if len(item["authors"]) > len(current["authors"]):
                current["authors"] = item["authors"]
    return sorted(
        merged.values(),
        key=lambda item: (item["date"] or str(item["year"]), item["id"] or ""),
        reverse=True,
    )


def esc(value):
    return html.escape(str(value), quote=True)


def publication_html(item, wordpress=False):
    authors = ", ".join(item["authors"])
    faculty = " ".join(item["faculty"])
    search = esc(" ".join([item["title"], authors, item["venue"], str(item["year"])]).lower())
    count = item["citedBy"]
    citation = f'{count} citation' if count == 1 else f'{count} citations' if count > 1 else ""
    details = " · ".join(value for value in (item["venue"], citation) if value)
    hashtag = TYPE_HASHTAGS.get(item["type"], f'#{item["type"]}')
    if wordpress:
        return (
            f'<article style="padding:18px 0;border-bottom:1px solid #dce7eb;">'
            f'<h3 style="margin:0 0 8px;font-size:17px;line-height:1.4;"><a href="{esc(item["url"])}" target="_blank" rel="noopener noreferrer" style="color:#073b4c;text-decoration:none;">{esc(item["title"])} ↗</a></h3>'
            f'<p style="margin:0 0 5px;color:#5c7079;font-size:13px;">{esc(authors)}</p>'
            f'<p style="margin:0 0 7px;color:#17323d;font-size:13px;"><em>{esc(details)}</em></p>'
            f'<div style="margin-top:8px;"><span style="display:inline-block;padding:2px 7px;border:1px solid #dce7eb;border-radius:4px;color:#008ca8;font-size:11px;font-weight:700;">{esc(hashtag)}</span></div></article>'
        )
    return (
        f'<article class="publication" data-faculty="{faculty}" data-type="{esc(item["type"])}" data-search="{search}">'
        f'<h3><a href="{esc(item["url"])}" target="_blank" rel="noopener noreferrer">{esc(item["title"])}<span aria-hidden="true"> ↗</span></a></h3>'
        f'<p class="authors">{esc(authors)}</p>'
        f'<p class="venue"><em>{esc(details)}</em></p>'
        f'<div class="badges"><span class="pub-type">{esc(hashtag)}</span></div></article>'
    )


def year_groups(publications):
    groups = {}
    for item in publications:
        groups.setdefault(str(item["year"]), []).append(item)
    return sorted(groups.items(), key=lambda group: group[0], reverse=True)


def page_template():
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Combined EMWaveLab faculty publications from OpenAlex"><meta name="theme-color" content="#073b4c">
<title>Publications | EMWaveLab</title>
<style>
:root{--navy:#073b4c;--teal:#008ca8;--green:#75c843;--ink:#17323d;--muted:#5c7079;--line:#dce7eb;--paper:#fff;--background:#f2f7f8}*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--background);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;line-height:1.55}a{color:inherit}a:focus-visible{outline:3px solid var(--green);outline-offset:4px}.back-to-top{position:fixed;right:16px;bottom:84px;z-index:20;display:flex;align-items:center;justify-content:center;width:44px;height:44px;border:1px solid var(--line);border-radius:50%;background:var(--navy);color:#fff;font-size:22px;line-height:1;text-decoration:none;box-shadow:0 4px 14px rgb(7 59 76 / 18%)}.back-to-top:hover{background:var(--teal)}.top{background:#fff;border-bottom:1px solid var(--line)}.wrap{width:min(1080px,calc(100% - 36px));margin:0 auto}.top-inner{padding:20px 0;display:flex;align-items:center;justify-content:space-between;gap:24px}.logo{width:min(300px,62vw);height:auto}.home{color:var(--navy);font-size:14px;font-weight:650;text-decoration:none}.hero{padding:48px 0 28px}.eyebrow{color:var(--teal);font-size:12px;font-weight:750;letter-spacing:.13em;text-transform:uppercase}.hero h1{margin:8px 0 10px;color:var(--navy);font-size:clamp(36px,6vw,58px);line-height:1.08;letter-spacing:-.035em}.hero p{max-width:700px;margin:0;color:var(--muted);font-size:17px}.stats{display:flex;flex-wrap:wrap;gap:12px;margin-top:24px}.stat{padding:12px 16px;background:#fff;border:1px solid var(--line);border-radius:8px}.stat strong{display:block;color:var(--navy);font-size:22px}.stat span{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.07em}.controls{position:sticky;top:0;z-index:5;padding:14px 0;background:rgb(242 247 248 / 96%);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}.control-grid{display:grid;grid-template-columns:2fr 1fr 1fr;gap:12px}input,select{width:100%;min-height:44px;padding:9px 12px;border:1px solid #bdced5;border-radius:7px;background:#fff;color:var(--ink);font:inherit;font-size:14px}.summary{display:flex;justify-content:space-between;gap:16px;margin-top:10px;color:var(--muted);font-size:12px}.years{margin:14px 0 0;display:flex;flex-wrap:wrap;gap:7px}.years a{padding:4px 9px;border:1px solid var(--line);border-radius:20px;background:#fff;color:var(--teal);font-size:12px;text-decoration:none}.year-group{padding-top:20px}.year-heading{display:flex;align-items:baseline;gap:10px;margin:0 0 4px;color:var(--navy);font-size:27px}.year-heading span{color:var(--muted);font-size:12px;font-weight:400}.publication{padding:20px 0;border-bottom:1px solid var(--line)}.publication h3{margin:0 0 8px;font-size:17px;line-height:1.4}.publication h3 a{color:var(--navy);text-decoration:none}.publication h3 a:hover{color:var(--teal);text-decoration:underline}.authors,.venue{margin:0 0 5px}.authors{color:var(--muted);font-size:13px}.venue{font-size:13px}.badges{margin-top:8px}.pub-type{display:inline-block;padding:2px 7px;border:1px solid var(--line);border-radius:4px;color:var(--teal);font-size:11px;font-weight:700}.empty{display:none;padding:35px 0;color:var(--muted);text-align:center}.source{margin:36px 0;color:var(--muted);font-size:12px}.source a{color:var(--teal)}footer{padding:20px 0 30px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}@media(max-width:650px){.top-inner{padding:15px 0}.home{font-size:12px}.hero{padding-top:34px}.back-to-top{right:12px;bottom:80px;width:40px;height:40px}.controls{position:relative}.control-grid{grid-template-columns:1fr}.summary{flex-direction:column;gap:2px}.publication h3{font-size:16px}}@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto}}
</style></head><body>
<a class="back-to-top" href="#top" aria-label="Back to top" title="Back to top">↑</a>
<header class="top" id="top"><div class="wrap top-inner"><a href="__LAB_URL__"><img class="logo" src="./assets/emwavelab-logo.svg" alt="EMWaveLab" width="1346" height="256"></a><a class="home" href="__LAB_URL__">Lab website ↗</a></div></header>
<main class="wrap"><section class="hero"><div class="eyebrow">EMWaveLab · University of Patras</div><h1>Research publications</h1><p>Combined scholarly output of the RF, Microwaves &amp; Wireless Communications Laboratory. Journal articles and conference papers appear together in reverse chronological order.</p><div class="stats"><div class="stat"><strong>__TOTAL__</strong><span>Publications</span></div><div class="stat"><strong>__FACULTY_COUNT__</strong><span>Faculty members</span></div><div class="stat"><strong>__LATEST_YEAR__</strong><span>Latest year</span></div></div></section>
<section class="controls" aria-label="Publication filters"><div class="control-grid"><label><span hidden>Search publications</span><input id="search" type="search" placeholder="Search title, author, or venue…"></label><label><span hidden>Faculty</span><select id="faculty"><option value="">All faculty</option>__FACULTY_OPTIONS__</select></label><label><span hidden>Type</span><select id="type"><option value="">Journals &amp; conferences</option>__TYPE_OPTIONS__</select></label></div><div class="summary"><span id="count">__TOTAL__ publications shown</span><span>Source: OpenAlex · Updated __DATE__</span></div><nav class="years" aria-label="Jump to year">__YEAR_LINKS__</nav></section>
<div id="publications">__PUBLICATIONS__</div><p class="empty" id="empty">No publications match the current filters.</p>
<section class="source"><strong>Data sources:</strong> <a href="https://openalex.org/" target="_blank" rel="noopener noreferrer">OpenAlex</a> author records __AUTHOR_LINKS__. Shared papers are deduplicated by DOI or OpenAlex work ID. Metadata and citation counts come from OpenAlex and may differ from Google Scholar.</section></main>
<footer><div class="wrap">Generated automatically · Last successful retrieval __TIMESTAMP__</div></footer>
<script>
(()=>{const search=document.querySelector('#search'),faculty=document.querySelector('#faculty'),type=document.querySelector('#type'),items=[...document.querySelectorAll('.publication')],groups=[...document.querySelectorAll('.year-group')],count=document.querySelector('#count'),empty=document.querySelector('#empty');function apply(){const query=search.value.trim().toLowerCase();let visible=0;for(const item of items){const matches=(!query||item.dataset.search.includes(query))&&(!faculty.value||item.dataset.faculty.split(' ').includes(faculty.value))&&(!type.value||item.dataset.type===type.value);item.hidden=!matches;if(matches)visible++}for(const group of groups){group.hidden=![...group.querySelectorAll('.publication')].some(item=>!item.hidden)}count.textContent=visible+' publication'+(visible===1?'':'s')+' shown';empty.style.display=visible?'none':'block'}for(const control of [search,faculty,type]){control.addEventListener('input',apply);control.addEventListener('change',apply)}})();
</script></body></html>"""


def render_page(dataset):
    publications = dataset["publications"]
    groups = year_groups(publications)
    types = sorted({item["type"] for item in publications})
    template = page_template()
    replacements = {
        "__LAB_URL__": "https://www.ece.upatras.gr/emwavelab/",
        "__TOTAL__": str(len(publications)),
        "__FACULTY_COUNT__": str(len(AUTHORS)),
        "__LATEST_YEAR__": str(groups[0][0]),
        "__DATE__": dataset["retrievedAt"][:10],
        "__TIMESTAMP__": dataset["retrievedAt"],
        "__FACULTY_OPTIONS__": "".join(f'<option value="{a["key"]}">{esc(a["name"])}</option>' for a in AUTHORS),
        "__TYPE_OPTIONS__": "".join(f'<option value="{esc(t)}">{esc(TYPE_LABELS.get(t,t.replace("-"," ").capitalize()))}</option>' for t in types),
        "__YEAR_LINKS__": "".join(f'<a href="#year-{esc(year)}">{esc(year)}</a>' for year, _ in groups),
        "__PUBLICATIONS__": "".join(
            f'<section class="year-group" id="year-{esc(year)}"><h2 class="year-heading">{esc(year)} <span>{len(items)} publications</span></h2>'
            + "".join(publication_html(item) for item in items)
            + "</section>"
            for year, items in groups
        ),
        "__AUTHOR_LINKS__": ", ".join(
            f'<a href="https://openalex.org/{a["openalex"]}" target="_blank" rel="noopener noreferrer">{esc(a["name"])}</a>'
            for a in AUTHORS
        ),
    }
    for key, value in replacements.items():
        template = template.replace(key, value)
    return template


def render_wordpress(dataset):
    publications = dataset["publications"]
    groups = year_groups(publications)
    parts = [
        '<div id="emw-page-top" style="width:min(1120px,calc(100% - 40px));margin:0 auto;padding:30px 0;color:#17323d;font-family:-apple-system,BlinkMacSystemFont,\'Segoe UI\',Arial,sans-serif;line-height:1.55;">',
        '<div style="margin-bottom:20px;"><h1 style="margin:0 0 10px;color:#073b4c;font-size:36px;">Research publications</h1>',
        f'<p style="margin:0;color:#5c7079;font-size:14px;">Combined scholarly output of EMWaveLab faculty · {len(publications)} publications · Source: <a href="https://openalex.org/" target="_blank" rel="noopener noreferrer" style="color:#008ca8;">OpenAlex</a> · Updated {dataset["retrievedAt"][:10]}</p></div>',
    ]
    year_links = "".join(
        f'<a href="#year-{esc(year)}" style="display:inline-block;padding:4px 9px;border:1px solid #dce7eb;border-radius:20px;background:#ffffff;color:#008ca8;font-size:12px;text-decoration:none;">{esc(year)}</a>'
        for year, _ in groups
    )
    parts.append(f'<nav aria-label="Jump to year" style="margin:18px 0 0;display:flex;flex-wrap:wrap;gap:7px;">{year_links}</nav>')
    for year, items in groups:
        parts.append(f'<section id="year-{esc(year)}" style="padding-top:18px;"><h2 style="margin:0 0 5px;color:#073b4c;font-size:27px;">{esc(year)} <span style="color:#5c7079;font-size:12px;font-weight:400;">{len(items)} publications</span></h2>')
        parts.extend(publication_html(item, wordpress=True) for item in items)
        parts.append('</section>')
    parts.append(f'<p style="margin-top:25px;color:#5c7079;font-size:11px;">Shared papers are deduplicated by DOI or OpenAlex work ID. Metadata and citation counts come from OpenAlex and may differ from Google Scholar. Last successful retrieval {dataset["retrievedAt"]}.</p><a href="#emw-page-top" aria-label="Back to top" title="Back to top" style="position:fixed;right:16px;bottom:84px;z-index:9999;display:flex;align-items:center;justify-content:center;width:44px;height:44px;border-radius:50%;background:#073b4c;color:#ffffff;font-size:22px;line-height:1;text-decoration:none;box-shadow:0 4px 14px rgba(7,59,76,.18);">↑</a></div>')
    return "".join(parts)


def write_outputs(dataset):
    data_path = ROOT / "data/publications.json"
    data_path.parent.mkdir(parents=True, exist_ok=True)
    data_path.write_text(json.dumps(dataset, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "index.html").write_text(render_page(dataset))
    fragment = render_wordpress(dataset)
    wordpress = ROOT / "wordpress"
    wordpress.mkdir(exist_ok=True)
    (wordpress / "publications-fragment.html").write_text(fragment + "\n")
    builder_path = wordpress / "page-builder-template.json"
    builder = json.loads(builder_path.read_text())
    builder[0]["items"][0]["value"]["content"] = fragment
    (wordpress / "publications-page-builder.json").write_text(
        json.dumps(builder, ensure_ascii=False, separators=(",", ":")) + "\n"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, help="Use a saved {authorKey: [works]} dataset")
    args = parser.parse_args()
    if args.input:
        datasets = json.loads(args.input.read_text())
    else:
        datasets = {author["key"]: fetch_author_works(author) for author in AUTHORS}
    publications = merge_publications(datasets)
    if len(publications) < 100:
        raise RuntimeError(f"Unexpectedly small combined dataset: {len(publications)} works")
    dataset = {
        "source": "OpenAlex",
        "authors": AUTHORS,
        "retrievedWorks": {key: len(works) for key, works in datasets.items()},
        "excludedTypes": sorted(EXCLUDED_TYPES),
        "retrievedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "totalWorks": len(publications),
        "publications": publications,
    }
    write_outputs(dataset)
    counts = Counter(faculty for item in publications for faculty in item["faculty"])
    print(f"Generated {len(publications)} combined publications: {dict(counts)}")
    print(f"Years: {len(year_groups(publications))}; outputs: index.html, data, and WordPress fragment/builder")


if __name__ == "__main__":
    main()
