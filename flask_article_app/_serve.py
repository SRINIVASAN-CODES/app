"""Boot the Flask app with seeded demo data for browser testing."""
import os, sys
os.environ["SECRET_KEY"] = "test"
os.environ["ANTHROPIC_API_KEY"] = "test-key"
sys.path.insert(0, os.path.dirname(__file__))
import config
config.Config.SQLALCHEMY_DATABASE_URI = "sqlite:////tmp/test_run.db"

from app import create_app
from models import db, User, Article, GenerationHistory, SearchHistory, ActivityLog, ArticleView
from datetime import datetime, timedelta

app = create_app()
with app.app_context():
    db.drop_all(); db.create_all()
    # Seed a test account
    u = User(name="Alex Rivera", email="alex@demo.local")
    u.set_password("demopass")
    db.session.add(u); db.session.commit()

    body = ("<p>Neil Armstrong was an American astronaut who became the first person "
            "to walk on the Moon on July 20, 1969.</p>"
            "<h2>The Apollo 11 mission</h2>"
            "<p>The mission launched from Kennedy Space Center on July 16, 1969.</p>"
            "<h3>Crew members</h3>"
            "<ul><li>Neil Armstrong</li><li>Buzz Aldrin</li><li>Michael Collins</li></ul>"
            "<h2>Legacy</h2>"
            "<p>His step onto the Moon inspired a whole generation.</p>")

    data = [
        ("Neil Armstrong: first man on the moon", "News Article", True),
        ("5 productivity habits of top writers",  "Listicle", True),
        ("How AI is reshaping journalism in 2026", "Tutorial", False),
        ("A beginner's guide to case studies",    "Case Study", True),
        ("Why blogs still matter in the age of TikTok", "Opinion / Editorial", False),
    ]
    ids = []
    for i, (t, tp, fav) in enumerate(data):
        a = Article(user_id=u.id, title=t, topic=t, article_type=tp, content=body,
                    is_favorite=fav, downloads=i, views=i * 3, reading_time_seconds=60 * (i + 2),
                    created_at=datetime.utcnow() - timedelta(days=i))
        db.session.add(a); db.session.flush()
        ids.append(a.id)
        db.session.add(GenerationHistory(user_id=u.id, article_id=a.id, topic=t, article_type=tp))
        db.session.add(ArticleView(user_id=u.id, article_id=a.id,
                                   viewed_at=datetime.utcnow() - timedelta(hours=i)))
    for q in ["Neil Armstrong", "AI journalism", "productivity", "AI journalism"]:
        db.session.add(SearchHistory(user_id=u.id, query=q))
    for act in ["register", "login", "generate_article", "edit_article", "download_article"]:
        db.session.add(ActivityLog(user_id=u.id, action=act, details="demo"))
    db.session.commit()

app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
