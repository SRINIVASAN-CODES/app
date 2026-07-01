import os
import secrets
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for, flash,
    jsonify, abort, session,
)
from flask_login import (
    LoginManager, login_user, logout_user, login_required, current_user,
)
from sqlalchemy import func, desc

from config import Config
from models import (
    db, User, PasswordReset, Article, GenerationHistory,
    SearchHistory, ActivityLog, ArticleView,
)
from ai_service import generate_article, ARTICLE_TYPES, sanitize_html


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(uid):
        return User.query.get(int(uid))

    # Create tables on startup
    with app.app_context():
        db.create_all()
        # Lightweight forward migration: add is_favorite if the column was missing
        # (for users upgrading from a previous version of the app).
        try:
            from sqlalchemy import inspect, text
            insp = inspect(db.engine)
            cols = {c["name"] for c in insp.get_columns("articles")}
            if "is_favorite" not in cols:
                with db.engine.begin() as conn:
                    conn.execute(text(
                        "ALTER TABLE articles ADD COLUMN is_favorite BOOLEAN NOT NULL DEFAULT 0"
                    ))
        except Exception:
            pass

    def log(action, details="", user_id=None):
        try:
            entry = ActivityLog(
                user_id=user_id if user_id is not None else (current_user.id if current_user.is_authenticated else None),
                action=action,
                details=details[:490],
            )
            db.session.add(entry)
            db.session.commit()
        except Exception:
            db.session.rollback()

    def humanize_ago(dt):
        if not dt:
            return ""
        delta = datetime.utcnow() - dt
        s = int(delta.total_seconds())
        if s < 60:
            return "just now"
        if s < 3600:
            return f"{s // 60}m ago"
        if s < 86400:
            return f"{s // 3600}h ago"
        if s < 604800:
            return f"{s // 86400}d ago"
        return dt.strftime("%b %d, %Y")

    app.jinja_env.filters["ago"] = humanize_ago

    # ---------- Auth ----------
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            if not name or not email or not password:
                flash("All fields are required.", "danger")
                return render_template("register.html")
            if len(password) < 6:
                flash("Password must be at least 6 characters.", "danger")
                return render_template("register.html")
            if User.query.filter_by(email=email).first():
                flash("Email already registered.", "danger")
                return render_template("register.html")
            user = User(name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            log("register", f"user={email}", user_id=user.id)
            login_user(user)
            flash("Welcome! Your account has been created.", "success")
            return redirect(url_for("dashboard"))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = User.query.filter_by(email=email).first()
            if not user or not user.check_password(password):
                flash("Invalid email or password.", "danger")
                return render_template("login.html")
            login_user(user)
            log("login", f"user={email}", user_id=user.id)
            return redirect(url_for("dashboard"))
        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        log("logout", f"user={current_user.email}")
        logout_user()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    @app.route("/forgot-password", methods=["GET", "POST"])
    def forgot_password():
        token_display = None
        reset_url = None
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            user = User.query.filter_by(email=email).first()
            if user:
                token = secrets.token_urlsafe(32)
                pr = PasswordReset(
                    user_id=user.id,
                    token=token,
                    expires_at=datetime.utcnow() + timedelta(hours=1),
                )
                db.session.add(pr)
                db.session.commit()
                token_display = token
                reset_url = url_for("reset_password", token=token, _external=True)
                log("forgot_password", f"user={email}", user_id=user.id)
            else:
                flash("No user found with that email.", "warning")
        return render_template(
            "forgot.html",
            token_display=token_display,
            reset_url=reset_url,
        )

    @app.route("/reset-password/<token>", methods=["GET", "POST"])
    def reset_password(token):
        pr = PasswordReset.query.filter_by(token=token, used=False).first()
        if not pr or pr.expires_at < datetime.utcnow():
            flash("Invalid or expired reset link.", "danger")
            return redirect(url_for("login"))
        if request.method == "POST":
            password = request.form.get("password", "")
            if len(password) < 6:
                flash("Password must be at least 6 characters.", "danger")
                return render_template("reset.html", token=token)
            user = User.query.get(pr.user_id)
            user.set_password(password)
            pr.used = True
            db.session.commit()
            log("password_reset", f"user={user.email}", user_id=user.id)
            flash("Password has been reset. Please log in.", "success")
            return redirect(url_for("login"))
        return render_template("reset.html", token=token)

    # ---------- Dashboard ----------
    @app.route("/")
    @login_required
    def dashboard():
        total_articles = Article.query.filter_by(user_id=current_user.id).count()
        active_articles = Article.query.filter_by(user_id=current_user.id, status="active").count()
        favorite_articles = Article.query.filter_by(user_id=current_user.id, is_favorite=True).count()
        total_downloads = db.session.query(func.coalesce(func.sum(Article.downloads), 0)).filter(
            Article.user_id == current_user.id
        ).scalar()
        total_gens = GenerationHistory.query.filter_by(user_id=current_user.id).count()
        recent = (
            Article.query.filter_by(user_id=current_user.id)
            .order_by(desc(Article.created_at))
            .limit(5)
            .all()
        )
        # Last 10 recently viewed articles (unique by article)
        recently_viewed = (
            db.session.query(Article, ArticleView.viewed_at)
            .join(ArticleView, ArticleView.article_id == Article.id)
            .filter(ArticleView.user_id == current_user.id)
            .order_by(desc(ArticleView.viewed_at))
            .limit(10)
            .all()
        )
        return render_template(
            "dashboard.html",
            total_articles=total_articles,
            active_articles=active_articles,
            favorite_articles=favorite_articles,
            total_downloads=total_downloads,
            total_gens=total_gens,
            recent=recent,
            recently_viewed=recently_viewed,
        )

    # ---------- Article generation ----------
    @app.route("/generate", methods=["GET"])
    @login_required
    def generate_page():
        return render_template("generate.html", article_types=ARTICLE_TYPES)

    @app.route("/api/generate", methods=["POST"])
    @login_required
    def api_generate():
        data = request.get_json(force=True, silent=True) or {}
        topic = (data.get("topic") or "").strip()
        article_type = (data.get("article_type") or "").strip()
        regenerate_id = data.get("regenerate_id")

        if not topic or not article_type:
            return jsonify({"error": "topic and article_type are required"}), 400

        try:
            result = generate_article(topic, article_type)
        except Exception as e:
            return jsonify({"error": str(e)}), 500

        if regenerate_id:
            article = Article.query.filter_by(id=int(regenerate_id), user_id=current_user.id).first()
            if not article:
                return jsonify({"error": "article not found"}), 404
            article.title = result["title"]
            article.content = result["content"]
            article.topic = topic
            article.article_type = article_type
            db.session.commit()
            db.session.add(GenerationHistory(
                user_id=current_user.id, article_id=article.id,
                topic=topic, article_type=article_type, action="regenerate",
            ))
            db.session.commit()
            log("regenerate_article", f"article_id={article.id}")
            return jsonify({
                "id": article.id, "title": article.title,
                "content": article.content, "article_type": article.article_type,
            })

        article = Article(
            user_id=current_user.id, title=result["title"],
            topic=topic, article_type=article_type, content=result["content"],
        )
        db.session.add(article)
        db.session.commit()
        db.session.add(GenerationHistory(
            user_id=current_user.id, article_id=article.id,
            topic=topic, article_type=article_type, action="generate",
        ))
        db.session.commit()
        log("generate_article", f"article_id={article.id}, topic={topic[:80]}")
        return jsonify({
            "id": article.id, "title": article.title,
            "content": article.content, "article_type": article.article_type,
        })

    # ---------- Article management ----------
    @app.route("/articles")
    @login_required
    def articles_list():
        q = (request.args.get("q") or "").strip()
        status = request.args.get("status", "active")
        query = Article.query.filter_by(user_id=current_user.id)
        if status == "favorites":
            query = query.filter_by(is_favorite=True)
        elif status in ("active", "archived"):
            query = query.filter_by(status=status)
        # 'all' → no filter
        if q:
            like = f"%{q}%"
            query = query.filter(
                (Article.title.ilike(like)) |
                (Article.topic.ilike(like)) |
                (Article.article_type.ilike(like))
            )
            db.session.add(SearchHistory(user_id=current_user.id, query=q))
            db.session.commit()
            log("search", f"q={q}")
        items = query.order_by(desc(Article.created_at)).all()
        return render_template("articles.html", items=items, q=q, status=status)

    @app.route("/articles/<int:aid>")
    @login_required
    def article_view(aid):
        article = Article.query.filter_by(id=aid, user_id=current_user.id).first_or_404()
        article.views = (article.views or 0) + 1
        # Upsert into recently-viewed history
        view = ArticleView.query.filter_by(user_id=current_user.id, article_id=aid).first()
        if view:
            view.viewed_at = datetime.utcnow()
        else:
            db.session.add(ArticleView(user_id=current_user.id, article_id=aid))
        db.session.commit()
        return render_template("article_view.html", article=article)

    @app.route("/articles/<int:aid>/edit", methods=["POST"])
    @login_required
    def article_edit(aid):
        article = Article.query.filter_by(id=aid, user_id=current_user.id).first_or_404()
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if not title or not content:
            flash("Title and content are required.", "danger")
            return redirect(url_for("article_view", aid=aid))
        article.title = title
        # Sanitize HTML on save — only whitelisted tags survive
        article.content = sanitize_html(content)
        db.session.commit()
        log("edit_article", f"article_id={aid}")
        flash("Article updated.", "success")
        return redirect(url_for("article_view", aid=aid))

    @app.route("/articles/<int:aid>/archive", methods=["POST"])
    @login_required
    def article_archive(aid):
        article = Article.query.filter_by(id=aid, user_id=current_user.id).first_or_404()
        article.status = "archived" if article.status == "active" else "active"
        db.session.commit()
        log("toggle_archive", f"article_id={aid}, status={article.status}")
        flash(f"Article {article.status}.", "info")
        return redirect(request.referrer or url_for("articles_list"))

    @app.route("/articles/<int:aid>/delete", methods=["POST"])
    @login_required
    def article_delete(aid):
        article = Article.query.filter_by(id=aid, user_id=current_user.id).first_or_404()
        # Cascade delete related view-history entries first (portable across DBs)
        ArticleView.query.filter_by(article_id=aid).delete()
        db.session.delete(article)
        db.session.commit()
        log("delete_article", f"article_id={aid}")
        flash("Article deleted.", "info")
        return redirect(url_for("articles_list"))

    @app.route("/api/articles/<int:aid>/toggle-favorite", methods=["POST"])
    @login_required
    def toggle_favorite(aid):
        article = Article.query.filter_by(id=aid, user_id=current_user.id).first_or_404()
        article.is_favorite = not bool(article.is_favorite)
        db.session.commit()
        log("toggle_favorite", f"article_id={aid}, favorite={article.is_favorite}")
        return jsonify({"is_favorite": bool(article.is_favorite)})

    @app.route("/api/articles/<int:aid>/track-download", methods=["POST"])
    @login_required
    def track_download(aid):
        article = Article.query.filter_by(id=aid, user_id=current_user.id).first_or_404()
        article.downloads = (article.downloads or 0) + 1
        db.session.commit()
        log("download_article", f"article_id={aid}")
        return jsonify({"downloads": article.downloads})

    @app.route("/api/articles/<int:aid>/track-reading", methods=["POST"])
    @login_required
    def track_reading(aid):
        data = request.get_json(force=True, silent=True) or {}
        seconds = int(data.get("seconds") or 0)
        if seconds <= 0 or seconds > 3600:
            return jsonify({"ok": False}), 400
        article = Article.query.filter_by(id=aid, user_id=current_user.id).first_or_404()
        article.reading_time_seconds = (article.reading_time_seconds or 0) + seconds
        db.session.commit()
        return jsonify({"ok": True, "total": article.reading_time_seconds})

    # ---------- Analytics ----------
    @app.route("/analytics")
    @login_required
    def analytics_page():
        return render_template("analytics.html")

    @app.route("/api/analytics")
    @login_required
    def api_analytics():
        uid = current_user.id
        total_articles = Article.query.filter_by(user_id=uid).count()
        total_downloads = db.session.query(func.coalesce(func.sum(Article.downloads), 0)).filter(
            Article.user_id == uid
        ).scalar()
        total_reading = db.session.query(func.coalesce(func.sum(Article.reading_time_seconds), 0)).filter(
            Article.user_id == uid
        ).scalar()
        total_gens = GenerationHistory.query.filter_by(user_id=uid).count()

        # By category (article_type)
        by_type = (
            db.session.query(Article.article_type, func.count(Article.id))
            .filter(Article.user_id == uid)
            .group_by(Article.article_type)
            .all()
        )
        category_labels = [t for t, _ in by_type]
        category_counts = [c for _, c in by_type]

        # Top searched topics
        top_search = (
            db.session.query(SearchHistory.query, func.count(SearchHistory.id))
            .filter(SearchHistory.user_id == uid)
            .group_by(SearchHistory.query)
            .order_by(desc(func.count(SearchHistory.id)))
            .limit(8)
            .all()
        )
        search_labels = [q for q, _ in top_search]
        search_counts = [c for _, c in top_search]

        # Articles per day (last 14 days)
        cutoff = datetime.utcnow() - timedelta(days=13)
        per_day = (
            db.session.query(func.date(Article.created_at), func.count(Article.id))
            .filter(Article.user_id == uid, Article.created_at >= cutoff)
            .group_by(func.date(Article.created_at))
            .order_by(func.date(Article.created_at))
            .all()
        )
        day_labels = [str(d) for d, _ in per_day]
        day_counts = [c for _, c in per_day]

        # Generation history (recent 10)
        history = (
            GenerationHistory.query.filter_by(user_id=uid)
            .order_by(desc(GenerationHistory.created_at))
            .limit(10)
            .all()
        )
        history_data = [{
            "topic": h.topic,
            "article_type": h.article_type,
            "action": h.action,
            "created_at": h.created_at.strftime("%Y-%m-%d %H:%M"),
        } for h in history]

        return jsonify({
            "totals": {
                "articles": total_articles,
                "downloads": int(total_downloads or 0),
                "reading_minutes": round((total_reading or 0) / 60, 1),
                "generations": total_gens,
            },
            "by_category": {"labels": category_labels, "counts": category_counts},
            "top_search": {"labels": search_labels, "counts": search_counts},
            "per_day": {"labels": day_labels, "counts": day_counts},
            "history": history_data,
        })

    # ---------- System logs ----------
    @app.route("/logs")
    @login_required
    def logs_page():
        items = (
            ActivityLog.query.filter_by(user_id=current_user.id)
            .order_by(desc(ActivityLog.created_at))
            .limit(200)
            .all()
        )
        return render_template("logs.html", items=items)

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=True)
