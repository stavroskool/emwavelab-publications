# EMWaveLab Combined Publications

Independent example that generates one combined, reverse-chronological publication list for EMWaveLab faculty and two presentations of that list:

- A searchable static GitHub Pages site with faculty/type filters and year navigation.
- An inline-styled WordPress fragment and GoodLayers Page Builder JSON for the lab's Publications page.

The existing personal homepage repository is not used or modified.

## Live examples

- GitHub Pages: https://stavroskool.github.io/emwavelab-publications/
- Lab WordPress page: https://www.ece.upatras.gr/emwavelab-publications/
- Repository: https://github.com/stavroskool/emwavelab-publications

## Sources and author IDs

- Stavros Koulouridis: OpenAlex `A5080284284`, ORCID `0000-0002-6102-7798`
- Stylianos (Stelios) D. Asimonis: OpenAlex `A5055356608`, ORCID `0000-0001-6296-7119`

The script retrieves all works for each verified OpenAlex author ID. Shared works are merged by normalized DOI, falling back to the OpenAlex work ID when no DOI exists. Journal articles and conference papers remain together in reverse chronological order with type labels. OpenAlex records of type `dissertation` are excluded because PhD records belong in the separate thesis section; exclusions and per-author retrieval counts are recorded in the generated JSON.

## Generate locally

```bash
python3 scripts/update_publications.py
```

The script uses only the Python standard library. On macOS installations that lack CA certificates, set `SSL_CERT_FILE` to a valid CA bundle before running it.

Generated files:

- `index.html`
- `data/publications.json`
- `wordpress/publications-fragment.html`
- `wordpress/publications-page-builder.json`

The script aborts on author-level request failures or an unexpectedly small combined dataset, preserving the last generated files.

## Scheduled generation

`.github/workflows/update.yml` runs on pushes, on demand, and on the first day of each month at 04:23 UTC. It commits changed generated files and requests a GitHub Pages rebuild.

Scheduled workflows can be delayed. Public-repository schedules can be disabled after 60 days without repository activity, so workflow status must be checked as part of interim operation.

## WordPress publication

The target is existing page post `10995` (`EMwavelab Publications`). The generated builder uses the tested GoodLayers wrapper and one inline-styled text box inside a centered 1120-pixel container. Page options are maintained separately in `wordpress/publications-page-options.json`; the generic theme page-title banner is disabled while the lab header/menu remains active.

Use the Page Builder save endpoint documented in the shared `EDITING_GUIDE.md`, replacing:

```javascript
post_id: '10995'
```

The `value` is the array from `wordpress/publications-page-builder.json`. Always back up the current builder first and verify the public page after saving. The original Publications page is record `10995` in `../backups/2026-12-22/wordpress-pages-raw-2026-12-22.json` within the shared project folder.

## Long-term hosting

GitHub Pages is an interim example only. The target is monthly OpenAlex retrieval by a university-scheduled script, publishing directly into WordPress. No Google Scholar integration or permanent public GitHub Pages dependency is required. The public example can be retired after the native workflow is approved and verified, subject to a separate user decision.

## WordPress API and security

API access can publish generated content automatically when the account has sufficient capabilities. The API does not bypass the account's existing permissions.

Recommended long-term setup:

- A dedicated account only on the EMWaveLab multisite site, with no other-site or network-administrator access.
- The minimum capabilities needed to edit/create lab pages and, if required, Contact Form 7 forms.
- An application password used only by this automation and stored in GitHub Secrets.
- Revocation/rotation procedures and a documented owner.
- HTTPS everywhere, no credentials in logs, source files, generated HTML, or the shared Drive folder.
- Optional server-side IP allowlisting for the API endpoint if the administrator supports it.

WordPress multisite can restrict an account to the lab site. Restricting access to individual posts requires custom permission rules; it is not provided by application passwords alone. Ask the administrator whether per-site and per-endpoint restrictions are available.

## Content policy

- Combined publication list only; no separate journal/conference lists.
- Citation counts are shown only when greater than zero; zero-citation text is omitted.
- Faculty names are available in the filter but are not repeated beneath each publication.
- Type-only hashtags are used: `#journal`, `#conference`, `#preprint`, and `#book-chapter`.
- Linked year placemarks are provided in both presentations; on desktop GitHub Pages they remain with the sticky filter controls.
- Every presentation includes an accessible fixed back-to-top anchor. Page Builder uses `#emw-page-top`; GitHub Pages uses `#top`. The button works without JavaScript and avoids the university chat widget.
- Full PhD records are useful and can be added later per faculty member.
- Undergraduate diploma theses should be selected examples rather than a large automatic list.
- Broader personal content remains on each faculty member's own homepage or university profile.

## Handoff and restoration

Every implementation change must update this repository's documentation and the shared `PROJECT_LOG.md` with the working method, relevant failures, backups, restoration steps, and verification results. This is a standing project requirement.
