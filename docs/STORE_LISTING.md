# Chrome Web Store listing (draft)

Everything to paste into the store's dashboard, and the file that proves each claim. The owner publishes it.
If the code changes, change this file and the privacy page too.

## Listing

**Name** (from the manifest): HireSafe

**Summary** (from the manifest): Select a job or internship message and check it for scam warning signs.

**Category:** choose the closest one the dashboard offers, for example Tools or Education. **Language:** English.

**Description:**

> HireSafe checks the text of a job or internship offer for common scam warning signs, such as being asked to pay
> before joining or to share an OTP. It is made for students in India.
>
> How to use it
> - Select the offer, right-click it and choose "Check with HireSafe".
> - Or click the HireSafe icon and choose "Check this page". You see the page's text first, and can edit it or cancel.
>
> What you get
> - A risk level, with the lines from the message that caused it.
> - What to do next, and a link to the full report.
>
> What it can't do
> - It can be wrong in both directions. It can miss a scam, and it can flag a genuine offer.
> - It checks only the text. It doesn't check whether the company, website or sender is genuine.
> - "Not enough information" doesn't mean that an offer is safe.
> - It doesn't read pictures, PDFs as a whole page, form fields or embedded frames. You can often select text in a PDF.
>
> Your privacy
> - It reads a page only after you click. It never reads pages in the background.
> - The text you check is sent to the HireSafe server. The first time you check selected text, and every time you check
>   a whole page, you see the text and confirm before it is sent.
> - Phone numbers, email names, ID numbers and other personal details are masked before the text is saved, where we can
>   detect them. Some can be missed.
> - Reports are deleted after 30 days. You can delete one sooner in the panel, until you close it or check something
>   else.
> - No account, ads or tracking.
>
> There is a limit on how many checks one internet connection can make.
>
> If you have lost money, call India's cybercrime helpline 1930 or go to https://cybercrime.gov.in.

**Proof of the claims about results**

| Claim | File |
|---|---|
| Finds payment requests, OTP requests and other signs | `services/api/app/rules/checks.py`, `ruleset.toml` |
| Shows the lines that caused the level | `apps/extension/components/Result.tsx` |
| Can be wrong in both directions | The disclaimer in `services/api/app/report/builder.py`; known mistakes in `docs/DECISIONS.md` (65, 71) |
| Doesn't check the company, website or sender | Waits for M2: `docs/DECISIONS.md` (17, 72) |
| Doesn't read form fields or frames when checking a page | `apps/extension/lib/page-text.ts` and its test |
| Limits on checks | `services/api/app/core/rate_limit.py` |

**Don't write:** that HireSafe catches every scam, that an offer is "safe" or "verified", any accuracy percentage, user
numbers, reviews, or the names of sites it "works on" unless you have tested them.

**Images**
- Store icon: `docs/store/icon-128.png`, 128 x 128 with the artwork inside the middle 96 x 96. The icons inside the
  extension are the same design, drawn larger.
- Two screenshots, 1280 x 800, taken by the owner: a report in the side panel, and the page preview. Use only the
  made-up offer in `docs/store/demo-offer.html`. `docs/store/fit-screenshot.ps1` gives them the exact size.

## Privacy tab

**Single purpose:** Check the text of a job or internship offer, chosen by the user, for scam warning signs.

**Reason for each permission**

| Permission | Text to paste |
|---|---|
| `activeTab` | Gives access to the current page only after the user clicks our toolbar icon or a right-click menu item. We use it to read the text the user asked to check, and to notice if they moved to another page, so that old text is never sent. |
| `contextMenus` | Adds two right-click items: "Check with HireSafe" for selected text and "Check this page with HireSafe". |
| `scripting` | Runs a small function from our own package in the current page, after a click, to read the selected text or the visible text of the page. It changes nothing on the page. |
| `sidePanel` | Shows the text preview and the report beside the page, so that the user can compare them. |
| Host permission: `https://api-production-af28ec72.up.railway.app/*` | This is HireSafe's own server. The extension sends the text to it, gets the report, and deletes the check when the user asks. It isn't used to read websites. |

Proof: `apps/extension/wxt.config.ts`, `entrypoints/background.ts`, `lib/selection.ts`, `lib/page.ts`, `lib/api.ts`. The
package is checked by `scripts/check_extension.py`.

**Remote code:** No. All code is inside the package.

**Data the extension handles** (the dashboard's wording may differ, so read each definition there)

| Type | Answer | Why |
|---|---|---|
| Website content | Yes | The text the user checks is sent to our server |
| Personal communications | Yes | That text can be an email or a chat message |
| Personally identifiable information | Yes | That text can contain names or phone numbers. We mask what we can detect, but only after it reaches our server |
| Location, if its definition includes IP addresses | Yes | The server turns the IP address into a keyed code to limit checks |
| Form data | Read the definition | "Check this page" never reads form fields, but a user can select text in a large text box and check it |
| Web browsing activity | No | The page's address is compared inside the browser and never sent |
| Authentication, financial or health information | No | We don't ask for it. A user could still include it in the text they check |

**Privacy policy address:** https://web-production-e2b94059.up.railway.app/privacy. Publish the updated page first.

**Promises to tick:** we don't sell the data, don't use it for anything except the check, and don't use it for loans or
credit. These are promises about what *you* do too: the policy limits when people may read users' data, so don't look
through saved checks.

## Privacy facts and their files

The text for users is on the website: `apps/web/src/app/privacy/page.tsx`.

| Fact | Where the code does it |
|---|---|
| **What:** only the text is sent, not the page's address or title | `createCheck` in `apps/extension/lib/api.ts` |
| **What:** like any website, the server also sees the IP address; only a keyed code of it is saved | `rate_limit_subject` in `services/api/app/core/client_ip.py` |
| **When:** the page is read only after a click | `apps/extension/entrypoints/background.ts`, `checkPage` in `lib/use-check.ts` |
| **When:** selected text is sent after the user accepts the first-use notice; later checks are sent straight after the menu click | `start` and `accept` in `apps/extension/lib/session.ts`, `lib/consent.ts` |
| **When:** page text is sent only after confirming the preview, every time | `checkPage` and `confirmPage` in `apps/extension/lib/session.ts` |
| **Where:** to one HTTPS address, HireSafe's API on Railway | `apps/extension/lib/config.ts`, `apps/extension/e2e/packaged.spec.ts` |
| **Where:** no AI company gets the text while `LLM_PROVIDER=fake` | `student_facing_llm` in `services/api/app/llm/factory.py` |
| **Saved:** only the masked text and its report; the original is never stored or queued | `create_check` in `services/api/app/api/checks.py`, `services/api/app/extraction/masking.py` |
| **Kept:** 30 days, then the report can't be opened and an hourly job deletes it | `_load` in `services/api/app/api/checks.py`, `delete_expired` in `services/api/app/jobs/maintenance.py`, `retention` in `services/api/app/jobs/tasks.py` |
| **Kept:** the code made from the IP address, less than 2 days | `delete_expired` in `services/api/app/jobs/maintenance.py` |
| **Kept:** backups, up to 6 more days | `scripts/db_backup.py` and the Railway setting in `docs/DEPLOY.md` (part 6) |
| **In the browser:** only a mark that the notice was accepted | `apps/extension/lib/consent.ts` |
| **Delete:** "Delete this check", until the panel closes or another check starts | `delete` in `apps/extension/lib/session.ts`, `delete_check` in `services/api/app/api/checks.py` |

The code can't prove the live server's settings. Before publishing, look at Railway and confirm that `LLM_PROVIDER` is
`fake`, that `REPORT_RETENTION_DAYS` is not set or is `30`, and that backups are kept for at most 6 days.

## Buying a domain before publishing

1. In Railway, add the new addresses to the web and API services, and add the DNS records at the domain seller.
2. In Railway, set `CORS_ORIGINS` (API) and `NEXT_PUBLIC_API_URL` (website) to the new addresses, then redeploy both.
3. In the repo, change the two live addresses in `apps/extension/lib/config.ts`, and the same addresses in its test, `e2e/packaged.spec.ts`, `e2e/launch.ts` and `scripts/check_extension.py`.
4. Run every check, build a new zip, and update the host permission and privacy address in this file and the dashboard.
5. Done before publishing, no student notices. Done later, the new host permission can disable the extension until each student accepts it.

## Order of work for the owner

1. Merge M4, let the website deploy, and check that the privacy page has the Chrome extension section.
2. Confirm the three Railway settings above.
3. Take the two screenshots.
4. Run `npm run zip` in `apps/extension`, then `py -3.12 scripts\check_extension.py`.
5. Upload the zip, paste the texts, and test the uploaded version yourself before making it public.
