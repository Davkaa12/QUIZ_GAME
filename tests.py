"""Ажиллуулах: python tests.py"""
import time

import app as app_module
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

# Тоглоомын дүрэм: хүрдээр сонгоно, нэг асуултад 2 удаа, зөв бол дуусна
g = Game([ChoiceQuestion("?", ["a", "b"], 0), ChoiceQuestion("?2", ["a", "b"], 1), ChoiceQuestion("?3", ["a", "b"], 0)])
assert g.spin(["Арслан"]) is None and g.next_question() and g.state == "open"   # асуулт тавиагүй бол хүрд эргэхгүй
assert g.spin(["Арслан"]) == ("Арслан", ["Арслан"]) and g.state == "answering"
assert g.judge(given=1) == ("Арслан", False, 0) and g.state == "open"            # буруу -> 0, дахин нэг хүрд
assert g.spin(["Арслан"]) is None                                               # хасагдсан нь хүрдэнд орохгүй
assert g.spin(["Арслан", "Бар"]) == ("Бар", ["Бар"])
assert g.judge(given=0) == ("Бар", True, 1) and g.state == "done"                # зөв -> +1, асуулт дуусна
assert g.picks == [{"given": 1, "correct": False}, {"given": 0, "correct": True}]  # ногоон/улаан
assert g.next_question() and g.spin(["Арслан", "Бар"]) and g.judge(given=0)[1] is False
assert g.spin(["Арслан", "Бар"]) and g.judge(given=0)[1] is False and g.state == "done"  # 2 удаа буруу -> дуусна
assert g.public()["answer"] == "b" and g.spin(["Заан"]) is None                  # 3 дахь хүрд байхгүй, хариулт ил
assert not g.set_time_limit(2) and not g.set_time_limit(601) and not g.set_time_limit("7") and g.set_time_limit(7) and g.answer_limit == 7
# Хариулах хугацаа: хуучин таймер (өөр turn) шийдэхгүй, өөрийн turn нь буруу гэж тооцно
g2 = Game([ChoiceQuestion("?", ["a", "b"], 0)]); g2.next_question()
assert g2.set_time_limit(20) and g2.spin(["Арслан"]) and 19 < g2.answer_deadline - time.time() <= 20
assert g2.judge(verdict=False, turn=g2.turn - 1) is None and g2.state == "answering"
assert g2.judge(verdict=False, turn=g2.turn) == ("Арслан", False, 0) and g2.state == "open"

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
assert rooms[code].game.state == "open"
teacher.emit("spin", {"code": code, "key": key})
holder = rooms[code].game.holder
me, me_tok, other, other_tok = (s1, tok1, s2, tok2) if rooms[code].roster.by_token(tok1).animal.name == holder else (s2, tok2, s1, tok1)
other.emit("answer", {"code": code, "token": other_tok, "given": 1})   # эрхгүй сурагч хариулж болохгүй
assert rooms[code].game.state == "answering"
app_module.NEXT_DELAY = 0.1
me.emit("answer", {"code": code, "token": me_tok, "given": 1})        # эрхтэй сурагч өөрөө сонгоно
assert rooms[code].scores.get(holder) == 1 and rooms[code].game.state == "done"
time.sleep(0.5)
assert rooms[code].game.index == 1 and rooms[code].game.state == "open"   # зөв бол дараагийн асуулт руу автоматаар

s1.disconnect()
assert not rooms[code].roster.by_token(tok1).connected
s1 = socketio.test_client(app)
s1.emit("student_join", {"code": code, "token": tok1})
assert rooms[code].roster.by_token(tok1).connected and len(rooms[code].state()["players"]) == 2

teacher.emit("end_game", {"code": code, "key": key})
final = rooms[code].state()
assert final["over"] and final["winners"] == [holder] and {p["name"] for p in final["players"]} == {"Бат", "Сараа"}
print("OK — бүх шалгалт амжилттай")
