"""Flask + Flask-SocketIO сервер. Тоглоомын бүх логик models.py-д (OOP)."""
import secrets

from flask import Flask, abort, jsonify, render_template, request
from flask_socketio import SocketIO, emit, join_room

from models import Room, make_question

app = Flask(__name__)
socketio = SocketIO(app, async_mode="threading")

# ponytail: ангиуд санах ойд — сервер дахин асахад устна, тиймээс заавал 1 worker. Олон сервер хэрэгтэй бол Redis.
rooms: dict[str, Room] = {}
NEXT_DELAY = 4  # дүн харуулах хугацаа (сек)
CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # андуурагдах O/0, I/1 хассан


# ───────────── HTTP ─────────────
@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/rooms")
def create_room():
    code = "".join(secrets.choice(CODE_CHARS) for _ in range(6))
    while code in rooms:
        code = "".join(secrets.choice(CODE_CHARS) for _ in range(6))
    key = secrets.token_urlsafe(16)
    rooms[code] = Room(code, key)
    return jsonify(code=code, key=key)


@app.get("/teacher/<code>")
def teacher(code):
    if code.upper() not in rooms:
        abort(404)
    return render_template("teacher.html", code=code.upper())


@app.get("/join/<code>")
def student(code):
    return render_template("student.html", code=code.upper())


# ───────────── Socket.IO ─────────────
def _room(data):
    return rooms.get(str((data or {}).get("code", "")).upper())


def _teacher_room(data):
    room = _room(data)
    if room and room.is_teacher((data or {}).get("key")):
        return room
    emit("error_msg", "Багшийн эрх баталгаажсангүй.")
    return None


def broadcast(room):
    socketio.emit("state", room.state(), to=room.code)


@socketio.on("teacher_join")
def teacher_join(data):
    room = _teacher_room(data)
    if room:
        join_room(room.code)
        emit("state", room.state())
        emit("questions", room.game.question_list())


@socketio.on("add_question")
def add_question(data):
    room = _teacher_room(data)
    if not room:
        return
    try:
        room.game.add_question(make_question(data))
    except ValueError as e:
        return emit("error_msg", str(e))
    emit("questions", room.game.question_list())
    broadcast(room)


@socketio.on("import_questions")
def import_questions(data):
    room = _teacher_room(data)
    if not room:
        return
    items = data.get("items")
    if not isinstance(items, list):
        return emit("error_msg", "Файлын бүтэц буруу байна.")
    added, errors = 0, []
    for item in items[:200]:  # ponytail: нэг удаад 200 хүртэл
        try:
            room.game.add_question(make_question(item if isinstance(item, dict) else {}))
            added += 1
        except ValueError as e:
            errors.append(str(e))
    emit("import_result", {"added": added, "failed": len(errors), "first_error": errors[0] if errors else ""})
    emit("questions", room.game.question_list())
    broadcast(room)


@socketio.on("set_time_limit")
def set_time_limit(data):
    room = _teacher_room(data)
    if not room:
        return
    if not room.game.set_time_limit(data.get("seconds")):
        return emit("error_msg", "Хугацаа 3–600 секундын хооронд байна.")
    broadcast(room)


@socketio.on("update_question")
def update_question(data):
    room = _teacher_room(data)
    if not room:
        return
    try:
        q = make_question(data)
    except ValueError as e:
        return emit("error_msg", str(e))
    index = data.get("index")
    if not (isinstance(index, int) and room.game.update_question(index, q)):
        return emit("error_msg", "Тавьсан асуултыг засах боломжгүй.")
    emit("questions", room.game.question_list())
    broadcast(room)


@socketio.on("remove_question")
def remove_question(data):
    room = _teacher_room(data)
    index = data.get("index")
    if room and isinstance(index, int) and room.game.remove_question(index):
        emit("questions", room.game.question_list())
        broadcast(room)


@socketio.on("move_question")
def move_question(data):
    room = _teacher_room(data)
    i, j = data.get("index"), data.get("to")
    if room and isinstance(i, int) and isinstance(j, int) and room.game.move_question(i, j):
        emit("questions", room.game.question_list())


@socketio.on("student_join")
def student_join(data):
    data = data or {}
    room = _room(data)
    if not room:
        return emit("join_error", {"msg": "Ийм анги олдсонгүй.", "reset": True})
    player = room.roster.by_token(data.get("token"))
    if player is None:
        name = str(data.get("name") or "").strip()[:20]
        if not name:
            return emit("join_error", {"msg": "Нэрээ бичнэ үү.", "reset": True})
        if room.game.state == "over":
            return emit("join_error", {"msg": "Тоглоом дууссан байна.", "reset": True})
        try:
            player = room.join(name)
        except ValueError as e:
            return emit("join_error", {"msg": str(e), "reset": True})
    player.sid, player.connected = request.sid, True
    join_room(room.code)
    emit("joined", {"token": player.token, "name": player.name, "animal": player.animal.to_dict()})
    broadcast(room)


@socketio.on("next_question")
def next_question(data):
    room = _teacher_room(data)
    if not room:
        return
    if not room.game.next_question():
        if room.game.state != "answering":
            emit("error_msg", "Дараагийн асуулт алга — эхлээд асуулт нэмнэ үү.")
        return
    emit("questions", room.game.question_list())
    broadcast(room)


@socketio.on("spin")
def spin(data):
    room = _teacher_room(data)
    if not room:
        return
    picked = room.spin()
    if not picked:
        return emit("error_msg", "Хүрдэнд сонгох идэвхтэй амьтан алга.")
    winner, eligible = picked
    socketio.emit("spin", {"winner": winner, "eligible": eligible}, to=room.code)
    _arm_timeout(room, extra=5)  # хүрд эргэх анимэйшн (~5 сек)
    broadcast(room)


def _arm_timeout(room, extra=0):
    """Хариулах хугацаанд хариулаагүй бол буруу гэж тооцно."""
    turn, limit = room.game.turn, room.game.answer_limit
    if extra:
        room.game.answer_deadline += extra

    def run():
        socketio.sleep(limit + extra + 0.3)
        _judge(room, verdict=False, turn=turn)
    socketio.start_background_task(run)


def _judge(room, **kw):
    result = room.judge(**kw)
    if result:
        socketio.emit("result", result, to=room.code)
        broadcast(room)
        if room.game.state == "done":
            _advance(room)


def _advance(room):
    """Зөв эсвэл 2 удаа буруу бол дүнг NEXT_DELAY сек харуулаад дараагийн асуулт руу шилжинэ."""
    index = room.game.index

    def run():
        socketio.sleep(NEXT_DELAY)
        if room.game.index == index and room.game.next_question():  # багш өөрөө шилжүүлээгүй бол
            broadcast(room)
    socketio.start_background_task(run)


@socketio.on("answer")  # хүрдээр сонгогдсон сурагч өөрөө хариулна, сервер шалгана
def answer(data):
    room = _room(data)
    player = room and room.roster.by_token((data or {}).get("token"))
    if player:
        _judge(room, given=data.get("given"), who=player.animal.name)


@socketio.on("end_game")
def end_game(data):
    room = _teacher_room(data)
    if room:
        room.end()
        broadcast(room)


@socketio.on("disconnect")
def on_disconnect(*_):
    for room in rooms.values():
        player = room.roster.by_sid(request.sid)
        if player:
            player.connected = False  # саарал болно, token-оор буцаж ороход сэргэнэ
            broadcast(room)


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=True, allow_unsafe_werkzeug=True)
