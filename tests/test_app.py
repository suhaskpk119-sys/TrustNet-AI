import io
import os
import tempfile
import unittest
from pathlib import Path
from app import create_app
from database.db import db
from database.models import Incident, IncidentIdentifier, Identifier
from modules.identifier_extractor import normalize_upi, normalize_phone, normalize_url, extract_identifiers
from modules.risk_analyzer import assess_identifier, risk_band
from modules.qr_scanner import parse_qr_payload
from modules.file_storage import validate_file
from modules.report_generator import generate_complaint_pdf
from modules.incident_analyzer import add_identifier


class TrustnetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.app = create_app({
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "AUTH_REQUIRED": False,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(root / 'test.db').as_posix()}",
            "UPLOAD_FOLDER": str(root / "uploads"),
            "REPORT_FOLDER": str(root / "reports"),
            "MAX_CONTENT_LENGTH": 10 * 1024 * 1024,
        })
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.drop_all()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.engine.dispose()
        self.ctx.pop()
        self.temp.cleanup()


    def test_workspace_authentication_gate(self):
        self.app.config["AUTH_REQUIRED"] = True
        page = self.client.get("/dashboard")
        self.assertEqual(page.status_code, 302)
        self.assertIn("/login", page.headers.get("Location", ""))
        api_response = self.client.post("/api/check-upi", json={"upi_id": "demo.pay@fictional"})
        self.assertEqual(api_response.status_code, 401)
        self.app.config["AUTH_REQUIRED"] = False

    def test_registration_and_login(self):
        response = self.client.post("/register", data={
            "name": "Demo User", "email": "demo@example.test",
            "password": "TrustnetPass123", "confirm_password": "TrustnetPass123",
        }, follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/dashboard", response.headers.get("Location", ""))
        with self.client.session_transaction() as sess:
            self.assertTrue(sess.get("user_id"))
            sess.clear()
        response = self.client.post("/login", data={"email": "demo@example.test", "password": "TrustnetPass123"})
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get("user_email"), "demo@example.test")
        response = self.client.post("/logout", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as sess:
            self.assertIsNone(sess.get("user_id"))

    def test_identifier_normalisation(self):
        self.assertEqual(normalize_upi("Demo.User@BANK"), "demo.user@bank")
        self.assertEqual(normalize_phone("+91 90000 00001"), "+919000000001")
        self.assertEqual(normalize_url("Example.COM/path"), "https://example.com/path")
        from modules.identifier_extractor import normalize_transaction_reference
        self.assertEqual(normalize_transaction_reference("utr-12345678"), "UTR12345678")
        with self.assertRaises(ValueError):
            normalize_upi("not-a-upi")

    def test_extractor(self):
        result = extract_identifiers("Pay demo.user@bank or call +91 9000000001. Visit https://example.com")
        self.assertIn("demo.user@bank", result["upi"])
        self.assertIn("+919000000001", result["phone"])
        self.assertTrue(any("example.com" in url for url in result["url"]))

    def test_qr_payload_parser(self):
        parsed = parse_qr_payload("upi://pay?pa=demo.user%40bank&pn=Demo%20Payee&am=10.00&cu=INR&tn=Test")
        self.assertTrue(parsed["is_upi"])
        self.assertEqual(parsed["fields"]["payee_upi_id"], "demo.user@bank")
        self.assertEqual(parsed["fields"]["amount"], "10.00")
        self.assertFalse(parse_qr_payload("https://example.com")["is_upi"])

    def test_risk_score_bands_and_single_unverified_is_limited(self):
        self.assertEqual(risk_band(29), "Low")
        self.assertEqual(risk_band(60), "High")
        result = assess_identifier([{"incident_id": 1, "verification_status": "Unverified"}])
        self.assertLess(result["score"], 30)
        self.assertIn("unverified", " ".join(result["reasons"]).lower())

    def test_historical_matching_and_check_route(self):
        a = Incident(title="Synthetic A", description="Example")
        b = Incident(title="Synthetic B", description="Example")
        db.session.add_all([a, b]); db.session.flush()
        add_identifier(a.id, "upi", "demo.pay@fictional", "demo_seed", "Unverified")
        add_identifier(b.id, "upi", "demo.pay@fictional", "demo_seed", "Corroborated")
        db.session.commit()
        self.assertEqual(IncidentIdentifier.query.count(), 2)
        response = self.client.post("/api/check-upi", json={"upi_id": "demo.pay@fictional"})
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["report_count"], 2)
        self.assertGreaterEqual(len(payload["matching_records"]), 2)

    def test_incident_creation(self):
        response = self.client.post("/api/incidents", json={
            "title": "Test incident", "description": "A sample event", "category": "UPI",
            "suspected_upi": "test.pay@fictional", "suspected_phone": "9000000001",
        })
        self.assertEqual(response.status_code, 201)
        incident_id = response.get_json()["incident_id"]
        incident = db.session.get(Incident, incident_id)
        self.assertIsNotNone(incident)
        self.assertEqual(len(incident.incident_identifiers), 2)

    def test_message_analysis_includes_historical_context(self):
        incident = Incident(title="Message history seed", description="Synthetic context")
        db.session.add(incident); db.session.flush()
        add_identifier(incident.id, "upi", "demo.pay@fictional", "demo_seed", "Unverified")
        db.session.commit()
        response = self.client.post("/api/analyze-message", json={"message": "URGENT: transfer now to demo.pay@fictional"})
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertIn("risk_level", payload)
        self.assertTrue(payload["matching_records"])
        self.assertTrue(payload["source_information"])
        self.assertTrue(payload["limitations"])

    def test_evidence_upload_validation(self):
        name, ext = validate_file("sample.txt", b"UPI ID demo.pay@fictional", {"txt"})
        self.assertEqual(ext, "txt")
        self.assertEqual(name, "sample.txt")
        with self.assertRaises(ValueError):
            validate_file("payload.exe", b"MZ", {"txt", "png"})
        with self.assertRaises(ValueError):
            validate_file("fake.pdf", b"not a pdf", {"pdf"})

    def test_evidence_upload_route_and_text_extraction(self):
        incident = Incident(title="Evidence test", description="Sample")
        db.session.add(incident); db.session.commit()
        response = self.client.post(
            f"/api/incidents/{incident.id}/evidence",
            data={"files": (io.BytesIO(b"Contact demo.pay@fictional or +91 9000000001"), "notes.txt")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        refreshed = db.session.get(Incident, incident.id)
        self.assertEqual(len(refreshed.evidence), 1)
        self.assertIn("demo.pay@fictional", refreshed.evidence[0].extracted_text)
        self.assertGreaterEqual(len(refreshed.incident_identifiers), 2)

    def test_pdf_generation(self):
        incident = Incident(title="PDF test", description="A report generation check with unsupported glyph ₹", amount=1250.00)
        db.session.add(incident); db.session.commit()
        pdf = generate_complaint_pdf(incident).read()
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 500)

    def test_graph_data_and_pages(self):
        incident = Incident(title="Graph test", description="Graph sample")
        db.session.add(incident); db.session.flush()
        add_identifier(incident.id, "phone", "+919000000001", "demo_seed", "Unverified")
        db.session.commit()
        self.assertEqual(self.client.get("/api/graph/data").status_code, 200)
        self.assertEqual(self.client.get("/api/graph").status_code, 200)
        landing = self.client.get("/")
        self.assertEqual(landing.status_code, 200)
        self.assertIn(b"trustnet-globe", landing.data)
        dashboard = self.client.get("/dashboard")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b"Your security overview", dashboard.data)
        graph_page = self.client.get("/api/graph")
        self.assertEqual(graph_page.status_code, 200)
        self.assertIn(b"graph3d.js", graph_page.data)
        self.assertEqual(self.client.get("/before-fraud").status_code, 200)
        self.assertEqual(self.client.get("/after-fraud").status_code, 200)


    def test_integrity_workflow(self):
        response = self.client.post('/api/incidents', json={'title':'Demo', 'amount':1250})
        self.assertEqual(response.status_code,201)
        key = response.json['incident_id']
        url = f'/api/incidents/{key}'
        upload = self.client.post(url+'/evidence',data={'files':(io.BytesIO(b'demo.collect@fictional'),'sample.txt')})
        self.assertEqual(upload.status_code,201)
        self.assertIn(b'verify-files',self.client.get(f'/incidents/{key}').data)
        def status():
            return self.client.get(url+'/integrity').json['files'][0]['status']
        self.assertEqual(status(),'Unchanged')
        self.assertIn('attachment', self.client.get(url+'/integrity?download=1').headers['Content-Disposition'])
        self.assertEqual(self.client.post(url+'/analyze').status_code,200)
        self.assertTrue(self.client.get(url+'/report').data.startswith(b'%PDF'))
        path = Path(db.session.get(Incident,key).evidence[0].file_path)
        path.write_bytes(b'edited')
        self.assertEqual(status(),'Changed')
        path.unlink()
        self.assertEqual(status(),'Missing')
        self.assertEqual(self.client.delete(url).status_code,200)
        from database.models import EvidenceDigest
        self.assertEqual(EvidenceDigest.query.count(),0)

    def test_failed_batch_cleanup(self):
        key = self.client.post('/api/incidents',json={'title':'Demo'}).json['incident_id']
        result = self.client.post(f'/api/incidents/{key}/evidence',data={'files':[
            (io.BytesIO(b'valid'),'first.txt'),(io.BytesIO(b'bad'),'second.png')]})
        self.assertEqual(result.status_code,400)
        self.assertFalse(list(Path(self.app.config['UPLOAD_FOLDER']).rglob('*.txt')))
        self.assertFalse(db.session.get(Incident,key).evidence)

    def test_amount_validation(self):
        for amount in ['NaN','inf',-1]:
            self.assertEqual(self.client.post('/api/incidents',json={'title':'Demo','amount':amount}).status_code,400)
        result = self.client.post('/api/incidents',json={'title':'Demo','amount':0})
        self.assertEqual(db.session.get(Incident,result.json['incident_id']).amount,0)


    def test_questions(self):
        for question,topic in [
            ('What should I do next?', 'now'), ('I shared my OTP','protect'),
            ('What evidence should I keep?', 'proof'), ('Where do I report this?', 'report'),
            ('Will I get my money back?', 'recovery'), ('what happened to me?', 'case'),
            ('weather tomorrow', 'unknown')]:
            response = self.client.post('/api/case-guide',json={'question':question})
            self.assertEqual(response.json['topic'], topic, question)
            self.assertIn('no-store',response.headers['Cache-Control'])

    def test_case_voice_privacy(self):
        key = self.client.post('/api/incidents',json={'title':'Private title','category':'Impersonation',
            'description':'Share OTP 123456 with test@fictional','amount':12500}).json['incident_id']
        self.client.post(f'/api/incidents/{key}/evidence',data={'files':(io.BytesIO(b'act now'),'demo.txt')})
        r = self.client.post('/api/case-guide',json={'incident_id':key})
        for token in [b'123456',b'test@fictional',b'Private title',b'12500',b'demo.txt']:
            self.assertNotIn(token,r.data)
        for token in [b'impersonation',b'pressure',b'credentials',b'1930',b'Attached files: 1']:
            self.assertIn(token,r.data)
        self.assertEqual(self.client.post('/api/case-guide',json={'incident_id':999}).status_code,404)
        self.assertEqual(self.client.post('/api/case-guide',json={'question':[]}).status_code,400)
        self.app.config['AUTH_REQUIRED'] = True
        self.assertEqual(self.client.post('/api/case-guide',json={}).status_code,401)

    def test_draft_guidance(self):
        r = self.client.post('/api/case-guide',json={'category':'Suspicious Link','description':'act now'})
        self.assertIn(b'Do not reopen',r.data)
        self.assertEqual(Incident.query.count(),0)
        self.assertIn('microphone=(self)',self.client.get('/after-fraud').headers['Permissions-Policy'])
        self.assertIn('microphone=()',self.client.get('/dashboard').headers['Permissions-Policy'])


    def test_seed_and_voice(self):
        from seed_demo_data import seed
        from modules.demo_cases import expanded_cases
        self.assertEqual(seed(),100)
        self.assertEqual(seed(),0)
        self.assertEqual(Incident.query.count(),100)
        self.assertEqual(self.client.get('/api/graph/data').json['incident_count'],100)
        samples = list(expanded_cases())
        self.assertEqual(len(set(r['category'] for r in samples)),6)
        case = Incident.query.filter_by(title=samples[4]['title']).one()
        response = self.client.post('/api/case-guide',json={'incident_id':case.id,'topic':'walk'})
        self.assertIn(b'fictional exercise',response.data)
        self.assertIn(b'refund message',response.data)
        self.assertNotIn(b'@fictional',response.data)
        for title in ['Refund QR code','Fake customer care','Withdrawal charge']:
            result=self.client.post('/api/case-guide',json={'question':'similar cases','description':title})
            self.assertIn(title,result.json['paragraphs'][0])
        none=self.client.post('/api/case-guide',json={'topic':'similar','description':' '})
        self.assertIn('could not find',none.json['paragraphs'][0])


    def test_history_seed(self):
        from seed_demo_data import initialize_demo
        self.assertEqual(initialize_demo(),100)
        self.assertEqual(initialize_demo(),0)
        self.assertIn(b"100 incident record(s)",self.client.get("/history").data)
        db.session.delete(Incident.query.first())
        db.session.commit()
        db.session.add(Incident(title="Preserve this case"))
        db.session.commit()
        r=self.client.post("/history/load-demo",follow_redirects=True)
        self.assertIn(b"101 incident record(s)",r.data)
        self.assertIn(b"Preserve this case",r.data)
        self.assertIn(b"Added 1 fictional",r.data)
        self.assertEqual(self.client.get("/history/load-demo").status_code,405)


if __name__ == "__main__":
    unittest.main()
