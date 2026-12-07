"""Ажиллуулах: python tests.py"""
from app import app, rooms, socketio
from models import (Bird, ChoiceQuestion, Game, LandAnimal, ScoreBoard, TextQuestion,
                    WaterAnimal, create_animals, make_question)

# OOP: polymorphism, encapsulation
animals = create_animals()
assert {type(a) for a in animals} == {Bird, LandAnimal, WaterAnimal} and len(animals) >= 20
assert len({a.move()["style"] for a in animals}) == 3
assert ChoiceQuestion("?", ["a", "b"], 1).check_answer(1) and not ChoiceQuestion("?", ["a", "b"], 1).check_answer("0")
assert TextQuestion("?", "Зөгийн бал", ["бал"]).check_answer("  ЗӨГИЙН   бал ")
for obj, attr in [(ScoreBoard(), "__scores"), (TextQuestion("?", "x"), "__answer")]:
    try:
        getattr(obj, attr)
        raise AssertionError(f"{attr} private биш байна")
    except AttributeError:
        pass

# Багшийн асуулт зохиох: баталгаажуулалт
for bad in [{"text": ""}, {"text": "?", "type": "choice", "options": ["a"], "answer": 0},
            {"text": "?", "type": "choice", "options": ["a", "b"], "answer": 5}, {"text": "?", "answer": "x"}]:
    try:
        make_question(bad)
        raise AssertionError(f"хүлээн авсан: {bad}")
    except ValueError:
        pass
q = make_question({"text": "Нийслэл?", "options": ["Дархан", "УБ"], "answer": 1, "category": " Газарзүй "})
assert q.check_answer(1) and q.category == "Газарзүй" and make_question({"text": "?", "options": ["a", "b"], "answer": 0}).category == "Ерөнхий"

# Тоглоомын дүрэм: түрүүлж гар өргөсөн нь түгжинэ, оноо, хасалт, хүрд
g = Game([ChoiceQuestion("?", ["a", "b"], 0), ChoiceQuestion("?2", ["a", "b"], 1)])
assert g.next_question() and g.state == "shown" and not g.raise_hand("Арслан")  # эхлүүлэхээс өмнө
assert g.start()
assert g.raise_hand("Арслан") and not g.raise_hand("Бар")
assert g.judge(given=1) == ("Арслан", False, -1)           # буруу -> -1, хасагдана
assert not g.raise_hand("Арслан") and g.state == "open"
assert g.spin(["Арслан"]) is None                           # хасагдсан нь хүрдэнд орохгүй
assert g.spin(["Арслан", "Бар"]) == ("Бар", ["Бар"])
assert g.judge(given=0) == ("Бар", True, 2)                 # хүрдээр зөв -> +2
assert g.picks == [{"given": 1, "correct": False}, {"given": 0, "correct": True}]  # ногоон/улаан
assert not g.raise_hand("Заан", now=g.deadline + 1)         # хугацаа дууссан
assert g.next_question() and g.state == "open"               # нэг удаа эхлүүлсэн бол дараагийнх шууд эхэлнэ
assert not g.set_time_limit(2) and not g.set_time_limit(601) and not g.set_time_limit("7") and g.set_time_limit(7) and g.set_time_limit(30) and g.time_limit == 30
g2 = Game([ChoiceQuestion("?", ["a", "b"], 0)]); g2.set_time_limit(45); g2.next_question(); g2.start()
assert round(g2.deadline - g2.started) == 45
# Хариулах хугацаа: хуучин таймер (өөр turn) шийдэхгүй, өөрийн turn нь буруу гэж тооцно
assert g2.set_time_limit(20, answer=True) and g2.answer_limit == 20 and g2.time_limit == 45
assert g2.raise_hand("Арслан") and 19 < g2.answer_deadline - g2.started - g2.holder_time <= 20.1
assert g2.judge(verdict=False, turn=g2.turn - 1) is None and g2.state == "answering"
assert g2.judge(verdict=False, turn=g2.turn) == ("Арслан", False, -1) and g2.state == "open"

# Socket урсгал: багш, 2 сурагч, тасрах/буцаж холбогдох, нэр нууц
code, key = (lambda r: (r["code"], r["key"]))(app.test_client().post("/api/rooms").get_json())
teacher = socketio.test_client(app)
teacher.emit("teacher_join", {"code": code, "key": key})
s1, s2 = socketio.test_client(app), socketio.test_client(app)
s1.emit("student_join", {"code": code, "name": "Бат"})
s2.emit("student_join", {"code": code, "name": "Сараа"})
tok1 = next(e for e in s1.get_received() if e["name"] == "joined")["args"][0]["token"]
tok2 = next(e for e in s2.get_received() if e["name"] == "joined")["args"][0]["token"]
state = rooms[code].state()
assert len(state["players"]) == 2 and all(p["name"] is None for p in state["players"])

teacher.emit("next_question", {"code": code, "key": key})     # асуултгүй бол эхлэхгүй
assert rooms[code].game.state == "idle"
s1.emit("add_question", {"code": code, "key": "буруу", "text": "?", "type": "text", "answer": "x"})
teacher.emit("add_question", {"code": code, "key": key, "text": "2+2?", "type": "choice", "options": ["3", "4"], "answer": 1})
assert rooms[code].state()["game"]["total"] == 1
teacher.emit("import_questions", {"code": code, "key": key, "items": [
    {"text": "Нийслэл?", "options": ["Дархан", "УБ"], "answer": 1}, {"text": ""}, "муу"]})
assert rooms[code].state()["game"]["total"] == 2
teacher.emit("update_question", {"code": code, "key": key, "index": 1, "text": "Нийслэл аль нь?",
                                 "options": ["Дархан", "УБ", "Эрдэнэт"], "answer": 1, "category": "Газарзүй"})
assert rooms[code].game.question_list()[1]["category"] == "Газарзүй"
teacher.emit("move_question", {"code": code, "key": key, "index": 1, "to": 0})
assert rooms[code].game.question_list()[0]["category"] == "Газарзүй"
teacher.emit("move_question", {"code": code, "key": key, "index": 0, "to": 1})
assert next(e for e in teacher.get_received() if e["name"] == "import_result")["args"][0]["failed"] == 2
assert "4" not in str(rooms[code].state()).replace(code, "")                   # хариулт сурагчдад цацагдахгүй
s1.emit("next_question", {"code": code, "key": "буруу"})    # сурагч багшийн эрхгүй
assert rooms[code].game.state == "idle"
teacher.emit("next_question", {"code": code, "key": key})
assert rooms[code].game.state == "shown"
teacher.emit("start_question", {"code": code, "key": key})
s2.emit("raise_hand", {"code": code, "token": tok2})
s1.emit("raise_hand", {"code": code, "token": tok1})
holder = rooms[code].game.holder
assert holder == rooms[code].roster.by_token(tok2).animal.name
s1.emit("answer", {"code": code, "token": tok1, "given": 1})   # эрхгүй сурагч хариулж болохгүй
assert rooms[code].game.state == "answering"
s2.emit("answer", {"code": code, "token": tok2, "given": 1})   # эрхтэй сурагч өөрөө сонгоно
assert rooms[code].scores.get(holder) == 1 and rooms[code].game.state == "done"

s1.disconnect()
assert not rooms[code].roster.by_token(tok1).connected
s1 = socketio.test_client(app)
s1.emit("student_join", {"code": code, "token": tok1})
assert rooms[code].roster.by_token(tok1).connected and len(rooms[code].state()["players"]) == 2

teacher.emit("end_game", {"code": code, "key": key})
final = rooms[code].state()
assert final["over"] and final["winners"] == [holder] and {p["name"] for p in final["players"]} == {"Бат", "Сараа"}
print("OK — бүх шалгалт амжилттай")
