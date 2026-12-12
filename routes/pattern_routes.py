from flask import Blueprint, render_template, request
import re

patterns_bp = Blueprint('patterns', __name__)

RULES = [
    ('Unusually high advertised returns', r'(?i)(guaranteed|assured|fixed|risk[- ]?free).{0,45}(returns?|profit|income)|(?:returns?|profit|income).{0,45}(guaranteed|assured|fixed|risk[- ]?free)|\b(?:[2-9]\d|\d{3,})\s?%\s?(?:daily|weekly|monthly|in\s?a\s?month|return)'),
    ('Pressure or artificial urgency', r'(?i)(limited time|act now|last chance|offer expires|today only|immediate deposit|urgently|within minutes)'),
    ('Requests to recruit others', r'(?i)(refer\s+(?:friends|people|others)|build\s+(?:your\s+)?team|downline|multi[- ]level|recruit\s+members)'),
    ('Withdrawal obstruction or extra fees', r'(?i)(withdrawal.{0,40}(?:blocked|pending|fee|tax|unlock)|pay.{0,30}(?:tax|fee|charge).{0,30}(?:withdraw|release)|unlock.{0,25}(?:funds|withdrawal))'),
    ('Move conversation or payment off-platform', r'(?i)(pay\s+(?:to|via)\s+(?:personal|private)|contact\s+me\s+on\s+whatsapp|telegram\s+(?:only|me)|outside\s+(?:the\s+)?platform)'),
    ('Credential or remote-access request', r'(?i)(share|send|tell\s+me).{0,30}(?:otp|upi\s+pin|password|cvv)|install.{0,30}(?:remote|screen\s?sharing|anydesk|teamviewer)'),
]

@patterns_bp.route('/patterns', methods=['GET', 'POST'])
def patterns_page():
    result = None
    narrative = ''
    if request.method == 'POST':
        narrative = (request.form.get('narrative') or '')[:12000]
        hits = [label for label, pattern in RULES if re.search(pattern, narrative)]
        score = min(100, len(hits) * 18)
        if hits:
            level = 'Elevated pattern signals' if len(hits) < 3 else 'Multiple strong warning signals'
        else:
            level = 'No configured patterns detected'
        result = {'hits': hits, 'score': score, 'level': level}
    return render_template('patterns.html', result=result, narrative=narrative)
