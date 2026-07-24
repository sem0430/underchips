import os
import random
from datetime import datetime

from flask import Flask, render_template, redirect, url_for, request, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user,
    login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'casino.db')}"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "먼저 로그인해 주세요."
login_manager.login_message_category = "warn"

STARTING_CHIPS = 1000


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(32), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    balance = db.Column(db.Integer, default=STARTING_CHIPS, nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    kind = db.Column(db.String(32))        # slots / blackjack / coinflip / admin_grant
    delta = db.Column(db.Integer)          # +- chips
    note = db.Column(db.String(120))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", backref="transactions")


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def log_tx(user, kind, delta, note=""):
    tx = Transaction(user_id=user.id, kind=kind, delta=delta, note=note)
    db.session.add(tx)


def admin_required(fn):
    from functools import wraps

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash("관리자만 접근할 수 있습니다.", "warn")
            return redirect(url_for("index"))
        return fn(*args, **kwargs)

    return wrapper


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if len(username) < 3:
            flash("아이디는 3자 이상이어야 합니다.", "warn")
        elif len(password) < 4:
            flash("비밀번호는 4자 이상이어야 합니다.", "warn")
        elif User.query.filter_by(username=username).first():
            flash("이미 존재하는 아이디입니다.", "warn")
        else:
            is_first_user = User.query.count() == 0
            user = User(username=username, is_admin=is_first_user)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash(
                "가입 완료! 관리자 계정으로 지정되었습니다." if is_first_user
                else f"가입 완료! {STARTING_CHIPS}칩으로 시작합니다.",
                "ok",
            )
            return redirect(url_for("index"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for("index"))
        flash("아이디 또는 비밀번호가 틀렸습니다.", "warn")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Core pages
# ---------------------------------------------------------------------------
@app.route("/")
@login_required
def index():
    recent = (
        Transaction.query.filter_by(user_id=current_user.id)
        .order_by(Transaction.created_at.desc())
        .limit(8)
        .all()
    )
    return render_template("index.html", recent=recent)


# ---------------------------------------------------------------------------
# Coinflip
# ---------------------------------------------------------------------------
@app.route("/coinflip", methods=["GET", "POST"])
@login_required
def coinflip():
    result = None
    if request.method == "POST":
        bet = int(request.form.get("bet", 0))
        pick = request.form.get("pick")  # "heads" or "tails"

        if bet <= 0 or bet > current_user.balance:
            flash("베팅 금액이 잘못됐습니다.", "warn")
        else:
            outcome = random.choice(["heads", "tails"])
            win = outcome == pick
            delta = bet if win else -bet
            current_user.balance += delta
            log_tx(current_user, "coinflip", delta, f"pick={pick} outcome={outcome}")
            db.session.commit()
            result = {"outcome": outcome, "win": win, "delta": delta, "bet": bet}

    return render_template("coinflip.html", result=result)


# ---------------------------------------------------------------------------
# Slots
# ---------------------------------------------------------------------------
SLOT_SYMBOLS = ["🍒", "🍋", "🔔", "⭐", "💎", "7️⃣"]
SLOT_WEIGHTS = [30, 25, 20, 15, 7, 3]
PAYOUTS = {
    "🍒": 2, "🍋": 2, "🔔": 4, "⭐": 6, "💎": 10, "7️⃣": 25,
}


@app.route("/slots", methods=["GET", "POST"])
@login_required
def slots():
    result = None
    if request.method == "POST":
        bet = int(request.form.get("bet", 0))

        if bet <= 0 or bet > current_user.balance:
            flash("베팅 금액이 잘못됐습니다.", "warn")
        else:
            reels = random.choices(SLOT_SYMBOLS, weights=SLOT_WEIGHTS, k=3)
            if reels[0] == reels[1] == reels[2]:
                mult = PAYOUTS[reels[0]]
                delta = bet * mult
            elif len(set(reels)) == 2:
                delta = bet  # small consolation win
            else:
                delta = -bet

            current_user.balance += delta
            log_tx(current_user, "slots", delta, f"reels={''.join(reels)}")
            db.session.commit()
            result = {"reels": reels, "delta": delta, "bet": bet}

    return render_template("slots.html", result=result)


# ---------------------------------------------------------------------------
# Blackjack (single-hand, dealer stands on 17, no split/double)
# ---------------------------------------------------------------------------
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]


def draw_card():
    return random.choice(RANKS)


def hand_value(hand):
    total = 0
    aces = 0
    for card in hand:
        if card == "A":
            total += 11
            aces += 1
        elif card in ("J", "Q", "K"):
            total += 10
        else:
            total += int(card)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


@app.route("/blackjack/start", methods=["POST"])
@login_required
def blackjack_start():
    bet = int(request.form.get("bet", 0))
    if bet <= 0 or bet > current_user.balance:
        return jsonify({"error": "베팅 금액이 잘못됐습니다."}), 400

    player = [draw_card(), draw_card()]
    dealer = [draw_card(), draw_card()]

    from flask import session
    session["bj_bet"] = bet
    session["bj_player"] = player
    session["bj_dealer"] = dealer
    session["bj_done"] = False

    state = {
        "player": player,
        "player_value": hand_value(player),
        "dealer_shown": dealer[0],
        "bet": bet,
    }

    if hand_value(player) == 21:
        return jsonify(_blackjack_settle(natural=True))

    return jsonify(state)


@app.route("/blackjack/hit", methods=["POST"])
@login_required
def blackjack_hit():
    from flask import session
    if session.get("bj_done"):
        return jsonify({"error": "게임이 이미 끝났습니다."}), 400

    player = session.get("bj_player", [])
    player.append(draw_card())
    session["bj_player"] = player
    value = hand_value(player)

    if value > 21:
        return jsonify(_blackjack_settle(bust=True))

    return jsonify({"player": player, "player_value": value})


@app.route("/blackjack/stand", methods=["POST"])
@login_required
def blackjack_stand():
    return jsonify(_blackjack_settle())


def _blackjack_settle(natural=False, bust=False):
    from flask import session
    bet = session.get("bj_bet", 0)
    player = session.get("bj_player", [])
    dealer = session.get("bj_dealer", [])
    p_val = hand_value(player)

    if not bust:
        d_val = hand_value(dealer)
        while d_val < 17:
            dealer.append(draw_card())
            d_val = hand_value(dealer)
    else:
        d_val = hand_value(dealer)

    if bust:
        delta = -bet
        outcome = "bust"
    elif natural and p_val == 21:
        delta = int(bet * 1.5)
        outcome = "blackjack"
    elif d_val > 21 or p_val > d_val:
        delta = bet
        outcome = "win"
    elif p_val == d_val:
        delta = 0
        outcome = "push"
    else:
        delta = -bet
        outcome = "lose"

    current_user.balance += delta
    log_tx(current_user, "blackjack", delta, f"outcome={outcome}")
    db.session.commit()

    session["bj_done"] = True

    return {
        "player": player,
        "player_value": p_val,
        "dealer": dealer,
        "dealer_value": d_val,
        "delta": delta,
        "outcome": outcome,
        "balance": current_user.balance,
    }


@app.route("/blackjack")
@login_required
def blackjack():
    return render_template("blackjack.html")


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------
@app.route("/admin")
@login_required
@admin_required
def admin_panel():
    users = User.query.order_by(User.created_at.asc()).all()
    return render_template("admin.html", users=users)


@app.route("/admin/grant", methods=["POST"])
@login_required
@admin_required
def admin_grant():
    user_id = int(request.form.get("user_id"))
    amount = int(request.form.get("amount", 0))
    note = request.form.get("note", "").strip()

    user = User.query.get_or_404(user_id)
    user.balance += amount
    log_tx(user, "admin_grant", amount, note or f"by {current_user.username}")
    db.session.commit()

    flash(f"{user.username}에게 {amount:+}칩 지급 완료.", "ok")
    return redirect(url_for("admin_panel"))


@app.route("/admin/delete_user", methods=["POST"])
@login_required
@admin_required
def admin_delete_user():
    user_id = int(request.form.get("user_id"))
    user = User.query.get_or_404(user_id)

    if user.id == current_user.id:
        flash("본인 계정은 여기서 삭제할 수 없습니다.", "warn")
        return redirect(url_for("admin_panel"))

    username = user.username
    Transaction.query.filter_by(user_id=user.id).delete()
    db.session.delete(user)
    db.session.commit()

    flash(f"{username} 계정을 삭제했습니다.", "ok")
    return redirect(url_for("admin_panel"))


# ---------------------------------------------------------------------------
# Balance API (for live display refresh)
# ---------------------------------------------------------------------------
@app.route("/api/balance")
@login_required
def api_balance():
    return jsonify({"balance": current_user.balance})


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, host="0.0.0.0", port=port)
