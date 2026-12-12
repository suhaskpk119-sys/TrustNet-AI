# TRUSTNET AI: three-level preventive checks

## Level 1 — TRUSTNET local history
UPI IDs, phone numbers and URLs are checked against the app's own SQLite incident identifiers and local rule signals. A local match is a warning for review, not proof of wrongdoing.

## Level 2 — I4C Suspect Repository (manual official check)
The result panel links to the official National Cyber Crime Reporting Portal repository. The user copies the identifier, opens the government page, selects the identifier type, enters the CAPTCHA and reads the result there. The government portal's CAPTCHA and result are deliberately not automated, scraped or represented as an API integration. The user can self-attest that no matching record appeared to reveal Level 3. I4C says the repository is based on public complaints, is incomplete and may contain errors.

Official pages:
- Identifiers (mobile, email, bank account, UPI, social media): https://cybercrime.gov.in/webform/suspect_search_repository.aspx
- Website/app search: https://cybercrime.gov.in/Webform/suspect_search_websites.aspx

## Level 3 — Scam Pattern Intelligence
The new `/patterns` page reviews user-provided descriptions for configured warning patterns: unusually high advertised returns, urgency, recruitment pressure, withdrawal barriers, off-platform payment requests and credential/remote-access requests. This is explainable prototype text matching, not a validated classifier, government result or proof of fraud. No-pattern output is not a safety guarantee.

## QR payment handoff
For a decoded UPI QR, the page retains the decoded payee details in the current browser result, offers Level 2 checking, and only reveals a UPI deep-link handoff after the user self-attests that the I4C search returned no match and separately consents to open a payment app. A local historical match suppresses the payment handoff. On supported Android devices, `upi://pay` may open the installed UPI app chooser. The user must inspect payee and amount in the payment app and approve there. The app cannot reliably enumerate installed payment apps from an ordinary website, and this is not a payment API or auto-payment integration. Desktop browsers may not support the handoff.

A clean local search, a government no-match result, a decoded QR, or no detected text patterns must never be described as proof that a beneficiary or QR is genuine.
