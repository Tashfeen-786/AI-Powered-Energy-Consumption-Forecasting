import unittest
from app import app
class APITests(unittest.TestCase):
 def setUp(self): self.c=app.test_client()
 def test_health(self): self.assertEqual(self.c.get('/api/health').status_code,200)
 def test_summary(self): self.assertGreater(self.c.get('/api/summary').json['observations'],1000)
 def test_forecast(self):
  r=self.c.post('/api/forecast',json={'horizon':6}); self.assertEqual(r.status_code,200); self.assertEqual(len(r.json['forecast']),6)
 def test_bad_horizon(self): self.assertEqual(self.c.post('/api/forecast',json={'horizon':25}).status_code,400)
 def test_upload_invalid(self): self.assertEqual(self.c.post('/api/upload',data={}).status_code,400)
 def test_home(self): self.assertIn(b'Developed by Mohammad Tashfeen',self.c.get('/').data)
if __name__=='__main__': unittest.main()
