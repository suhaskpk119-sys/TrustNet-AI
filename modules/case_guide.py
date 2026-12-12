"""Local nearest-example intent retrieval with bounded, reviewed responses."""
from functools import lru_cache
from .message_analyzer import RULES

EXAMPLES = {
    "similar": ["similar cases", "show me an example", "compare this incident", "similar scams", "has this happened before"],
    "walk": ["walk me through this", "guided walkthrough", "full safety briefing"],
    "case": ["explain my case", "what happened to me", "summarize incident", "is this a scam", "why is this suspicious", "what does the match mean"],
    "now": ["what should I do now", "next steps", "money deducted lost money", "help immediately", "contact my bank", "unauthorized payment", "block my card"],
    "report": ["how do I report fraud", "file complaint police", "helpline number 1930", "where to complain", "cybercrime portal", "track complaint status"],
    "proof": ["what evidence should I save", "which documents do I need", "proof screenshots receipts", "upload files", "download pdf report"],
    "protect": ["keep safe in future", "protect my account", "shared otp pin password", "clicked a link", "prevent fraud", "installed remote access app", "secure phone"],
    "recovery": ["will I get my money back", "refund recovery", "recover my money", "can I get a refund", "someone wants a recovery fee"],
}

@lru_cache(maxsize=1)
def index():
    from sklearn.feature_extraction.text import TfidfVectorizer
    pairs = [(key, phrase) for key, examples in EXAMPLES.items() for phrase in examples]
    model = TfidfVectorizer(stop_words=["a","the","this","my","me","how","can","is","should","what","to","do","in","it","are","for","an","of","who","where","will","on","and"], ngram_range=(1, 2))
    vectors = model.fit_transform([phrase for _, phrase in pairs])
    return model, vectors, [key for key, _ in pairs]


def classify(question):
    model, vectors, labels = index()
    scores = (vectors @ model.transform([question]).T).toarray().ravel()
    return labels[scores.argmax()] if scores.max() >= .32 else "unknown"


CATEGORIES = {
    "UPI / Payment Request": ("a UPI payment request", "Decline unfamiliar collect requests. Never enter a UPI PIN to receive a payment."),
    "Impersonation": ("possible impersonation", "End the conversation and call the organisation using a number you find independently."),
    "Suspicious Link": ("a suspicious link", "Do not reopen the link. Use the official app to check your account."),
    "Card / Banking": ("a card or banking concern", "If your card details were exposed, ask your bank to block the affected card immediately."),
    "Investment / Trading": ("an investment or trading concern", "Do not send more money to unlock a withdrawal or promised profit."),
    "Payment Redirection": ("possible payment redirection", "Verify any changed payment instructions with the intended recipient using a previously known number."),
}
BANK = "If money moved unexpectedly or you suspect a fraudulent payment, contact your bank immediately through its official app or the number on your card. Ask them to secure the affected account and record the transaction dispute. In India, call 1930 immediately for financial cyber fraud. Do not wait to finish this form."
REPORT = "In India, call 1930 for financial cyber fraud. Complete your complaint at cybercrime.gov.in and follow the instructions in the acknowledgement message. Save the reference numbers from the bank and the portal for follow-up. Saving a case here does not file a complaint."
SAFE = "Never give anyone a one-time password, PIN or banking password. If you shared credentials or allowed remote access, use a different trusted device to contact the bank immediately and reset affected passwords. Turn on transaction alerts and review new activity."
PROOF = "Keep original payment receipts, transaction references, messages, timestamps and bank responses. Keep originals unchanged. Use redacted copies for any demo. The PDF is a draft for your review."
RECOVERY = "Only your bank can assess the dispute and available recovery options. Recovery is not guaranteed. Do not pay anyone who promises a refund for a fee. Follow up with the bank using your complaint number."
SIGNALS = ["pressure to act quickly", "a reference to sharing credentials", "threats or account restrictions", "a promised reward", "a payment instruction", "a claim of official support"]


def guide(topic, draft, incident=None, analysis=None):
    if incident is not None:
        category, description = incident.category, incident.description
        amount = incident.amount is not None
        files = incident.evidence
    else:
        category = draft.get('category', '')
        description = draft.get('description', '')[:12000]
        amount = draft.get('has_amount') is True
        files = []
    name, advice = CATEGORIES.get(category, ('a possible fraud incident', 'Pause contact and independently verify the request.'))
    summary = []
    if topic == "similar":
        return [comparison(description or ""), advice]
    if incident is not None and incident.status == "Seeded demo":
        from .demo_cases import expanded_cases
        # Speak only the bundled scenario, never free text from database rows.
        sample = next((r for r in expanded_cases() if r["title"] == incident.title
                       and r["description"] == description), None)
        summary.append("This is a fictional exercise. " + (sample["description"].removeprefix("Synthetic exercise. ") if sample else "No real transaction is represented."))
    if incident is None and not (category or description.strip() or amount):
        summary.append("You can get help before saving anything. Choose the incident category or describe what happened below, then select Explain my case again.")
    else:
        summary.append(("Your saved record" if incident else "Your draft") + " describes " + name + ".")
    if amount:
        summary.append("An amount is listed. Check your official statement to confirm whether money left the account.")
    texts = [description or ""] + [(f.extracted_text or "")[:12000] for f in files]
    hits = [label for label, (_, rule, _) in zip(SIGNALS, RULES) if any(rule.search(t) for t in texts)]
    if hits:
        summary.append("The wording mentions " + " and ".join(hits[:2]) + ". Check the original context. These clues alone cannot establish fraud.")
    if incident is not None:
        summary.append(f"Attached files: {len(files)}.")
        if any(not (f.extracted_text or '').strip() for f in files):
            summary.append("Some files have no readable text. Review the originals manually.")
        count = len({m['matched_incident_id'] for m in analysis['matches']})
        if count:
            summary.append(f"Other local records with a shared identifier: {count}. This may include demo data and does not identify a perpetrator.")
    return {
        'walk': ["First, protect your account.", BANK, "Here is what the record shows."] + summary + [advice, "Next, keep a record.", PROOF, "For follow-up, keep your complaint reference and check for further transactions. Never share passwords or one-time codes."],
        'case': summary + [advice, BANK],
        'now': [BANK, advice, "Keep the bank's acknowledgement and save the original messages."],
        'report': [REPORT],
        'proof': [PROOF, "Review the evidence index and check each original against the extracted text." if files else "You can report immediately without uploading anything here."],
        'protect': [advice, SAFE],
        'recovery': [RECOVERY, BANK],
        'unknown': ["I can help with your case, immediate steps, reporting, evidence, account safety or recovery. Choose a topic below.", BANK],
    }[topic]


@lru_cache(maxsize=1)
def scenario_index():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from .demo_cases import scenarios
    model = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = model.fit_transform([r['title']+' '+r['scenario'] for r in scenarios()])
    return model, matrix


def comparison(text):
    from .demo_cases import scenarios
    model, matrix = scenario_index()
    scores = (matrix @ model.transform([text]).T).toarray().ravel()
    best = scores.argmax()
    if scores[best] < .24 or sorted(scores)[-2] > scores[best] - .05:
        return "I could not find a clear example. Add a short description of the request without any personal details. A missing match does not establish safety."
    example = scenarios()[best]
    return "A similar fictional example is " + example["title"] + ". " + example["scenario"] + " This comparison uses wording only. It cannot confirm fraud or link people."
