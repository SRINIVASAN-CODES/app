"""FULL end-to-end smoke test — every feature."""
import os, sys, time
from unittest.mock import patch

os.environ["SECRET_KEY"] = "test"
os.environ["ANTHROPIC_API_KEY"] = "test-key"
sys.path.insert(0, os.path.dirname(__file__))
import config
config.Config.SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"

from app import create_app
app = create_app()
c = app.test_client()

# ============ AUTH ============
r = c.post("/register", data={"name":"Alex","email":"a@a.com","password":"secret123"})
assert r.status_code in (302, 303)
print("PASS  auth: register")

r = c.post("/login", data={"email":"a@a.com","password":"secret123"})
assert r.status_code in (302, 303)
print("PASS  auth: login")

# forgot-password (shows on-screen token)
c.get("/logout")
r = c.post("/forgot-password", data={"email":"a@a.com"})
assert r.status_code == 200 and b"Reset link generated" in r.data
print("PASS  auth: forgot-password shows token")

# bad login
r = c.post("/login", data={"email":"a@a.com","password":"nope"})
assert b"Invalid email or password" in r.data
print("PASS  auth: bad login rejected")

# re-login
c.post("/login", data={"email":"a@a.com","password":"secret123"})

# ============ AI GENERATE (HTML) ============
HTML = ("<h1>Test Article</h1>"
        "<p>Intro paragraph.</p>"
        "<h2>Section</h2><p>Content.</p>"
        "<ul><li>Bullet</li></ul>"
        "<script>alert('xss')</script>"
        '<img src=x onerror=alert(1)>')
class FB:
    type="text"; text=HTML
class FM: content=[FB()]

with patch("ai_service._get_client") as m:
    m.return_value.messages.create.return_value = FM()
    r = c.post("/api/generate", json={"topic":"Test","article_type":"Blog Post"})
    d = r.get_json()
    aid = d["id"]
    assert d["title"] == "Test Article"
    assert "<h1" not in d["content"].lower()
    assert "<script" not in d["content"].lower()
    assert "<img" not in d["content"].lower()
    assert "onerror" not in d["content"].lower()
print("PASS  ai: generate + sanitize output")

# Regenerate
with patch("ai_service._get_client") as m:
    m.return_value.messages.create.return_value = FM()
    r = c.post("/api/generate", json={"topic":"Test 2","article_type":"News Article","regenerate_id":aid})
    assert r.status_code == 200
print("PASS  ai: regenerate")

# ============ ARTICLE CRUD ============
r = c.get(f"/articles/{aid}")
assert r.status_code == 200
assert b"Section" in r.data
print("PASS  article: view")

r = c.post(f"/articles/{aid}/edit", data={"title":"Edited","content":"<p>New</p><script>x</script>"})
assert r.status_code in (302, 303)
with app.app_context():
    from models import Article
    a = Article.query.get(aid)
    assert a.title == "Edited" and "<script" not in a.content.lower()
print("PASS  article: edit + sanitize")

r = c.post(f"/articles/{aid}/archive")
assert r.status_code in (302, 303)
print("PASS  article: archive")

# Search
r = c.get("/articles?q=Edited")
assert b"Edited" in r.data
print("PASS  article: search")

# ============ FAVORITE ============
r = c.post(f"/api/articles/{aid}/toggle-favorite")
assert r.get_json()["is_favorite"] is True
r = c.get("/articles?status=favorites")
assert b"bi-star-fill" in r.data
print("PASS  favorite: toggle + filter")

# ============ ANALYTICS / TRACKING ============
r = c.post(f"/api/articles/{aid}/track-download")
assert r.get_json()["downloads"] == 1
print("PASS  tracking: download")

r = c.post(f"/api/articles/{aid}/track-reading", json={"seconds":30})
assert r.get_json()["ok"] is True
print("PASS  tracking: reading time")

r = c.get("/api/analytics")
d = r.get_json()
assert d["totals"]["articles"] == 1
assert d["totals"]["downloads"] == 1
assert d["totals"]["generations"] == 2
print("PASS  analytics: JSON API")

r = c.get("/analytics")
assert r.status_code == 200 and b"Export as PDF" in r.data
print("PASS  analytics: page renders")

# ============ RECENTLY VIEWED ============
# Create + view a few more
with patch("ai_service._get_client") as m:
    m.return_value.messages.create.return_value = FM()
    for i in range(3):
        rr = c.post("/api/generate", json={"topic":f"t{i}","article_type":"Blog Post"})
        c.get(f"/articles/{rr.get_json()['id']}")
        time.sleep(0.01)
r = c.get("/")
assert b"Recently viewed" in r.data
assert r.data.count(b"recent-view-item") >= 3
print("PASS  recently viewed: dashboard section")

# ============ LOGS ============
r = c.get("/logs")
assert r.status_code == 200
print("PASS  system: activity logs page")

# ============ DELETE ============
r = c.post(f"/articles/{aid}/delete")
assert r.status_code in (302, 303)
with app.app_context():
    from models import Article, ArticleView
    assert Article.query.get(aid) is None
    assert ArticleView.query.filter_by(article_id=aid).count() == 0
print("PASS  article: delete cascades")

print("\n[OK] ALL SMOKE TESTS PASSED ({} features verified)".format(15))
