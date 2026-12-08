"""«Асуулт хариулт» — OOP загварууд.

Class        : Animal, Question, Player, Roster, ScoreBoard, Game, Room
Object       : create_animals() нь Bird / LandAnimal / WaterAnimal объектууд үүсгэнэ
Encapsulation: __answer, __is_answered, __scores, __owners, __lock ... зөвхөн методоор хандана
Inheritance  : Bird/LandAnimal/WaterAnimal <- Animal,  ChoiceQuestion/TextQuestion <- Question
Polymorphism : move() амьтны төрөл бүрт, check_answer() асуултын төрөл бүрт өөр ажиллана
"""
import random
import secrets
import threading
import time


# ───────────────────────── Амьтад ─────────────────────────
class Animal:
    kind = "animal"

    def __init__(self, name, emoji):
        self.name = name
        self.emoji = emoji

    def move(self):
        """Хөдөлгөөний параметр. Дэд класс бүр дахин тодорхойлно (override)."""
        return {"style": "idle", "speed": 0.5, "wave": 0}

    def to_dict(self):
        return {"name": self.name, "emoji": self.emoji, "kind": self.kind, "move": self.move()}


class Bird(Animal):
    kind = "bird"

    def move(self):  # Шувуу: хурдан нисэж, далавчлан дээш доош их савлана
        return {"style": "fly", "speed": 2.2, "wave": 28}


class LandAnimal(Animal):
    kind = "land"

    def move(self):  # Хуурай газрын: дунд хурдтай алхаж, бага зэрэг дэвхцэнэ
        return {"style": "walk", "speed": 1.3, "wave": 6}


class WaterAnimal(Animal):
    kind = "water"

    def move(self):  # Усны: удаан, долгион мэт гулсаж сэлнэ
        return {"style": "swim", "speed": 0.8, "wave": 16}


def create_animals():
    """Bird, LandAnimal, WaterAnimal классуудаас объект үүсгэнэ (20-оос олон)."""
    birds = [("Бүргэд", "🦅"), ("Шар шувуу", "🦉"), ("Тогос", "🦚"), ("Оцон шувуу", "🐧"),
             ("Тоть", "🦜"), ("Хун", "🦢"), ("Тахиа", "🐔"), ("Нугас", "🦆")]
    land = [("Арслан", "🦁"), ("Бар", "🐯"), ("Заан", "🐘"), ("Үнэг", "🦊"), ("Баавгай", "🐻"),
            ("Морь", "🐴"), ("Туулай", "🐰"), ("Сармагчин", "🐵"), ("Тэмээ", "🐫"), ("Тахь", "🦓")]
    water = [("Халим", "🐳"), ("Дельфин", "🐬"), ("Наймаалж", "🐙"), ("Акул", "🦈"),
             ("Загас", "🐠"), ("Яст мэлхий", "🐢"), ("Хавч", "🦀"), ("Далайн хав", "🦭")]
    return ([Bird(n, e) for n, e in birds]
            + [LandAnimal(n, e) for n, e in land]
            + [WaterAnimal(n, e) for n, e in water])


# ───────────────────────── Асуултууд ─────────────────────────
class Question:
    kind = "question"

    def __init__(self, text, answer, category="Ерөнхий"):
        self.text = text
        self.category = category
        self.__answer = answer
        self.__is_answered = False

    def _correct_answer(self):
        """Дэд классуудад зориулсан хамгаалагдсан хандалт."""
        return self.__answer

    def check_answer(self, given):
        raise NotImplementedError

    def reveal_answer(self):
        return str(self.__answer)

    def mark_answered(self):
        self.__is_answered = True

    @property
    def is_answered(self):
        return self.__is_answered

    def to_dict(self):
        return {"type": self.kind, "text": self.text, "category": self.category}


class ChoiceQuestion(Question):
    kind = "choice"

    def __init__(self, text, options, answer_index, category="Ерөнхий"):
        super().__init__(text, answer_index, category)
        self.options = options

    def check_answer(self, given):  # сонгосон хувилбарын индексийг харьцуулна
        try:
            return int(given) == self._correct_answer()
        except (TypeError, ValueError):
            return False

    def reveal_answer(self):
        return self.options[self._correct_answer()]

    def to_dict(self):
        return {**super().to_dict(), "options": self.options}


class TextQuestion(Question):
    kind = "text"

    def __init__(self, text, answer, aliases=()):
        super().__init__(text, answer)
        self.__accepted = {self._norm(a) for a in (answer, *aliases)}

    @staticmethod
    def _norm(s):
        return " ".join(str(s).lower().split())

    def check_answer(self, given):  # том/жижиг үсэг, илүү зай үл хамааран бичвэрийг харьцуулна
        return self._norm(given) in self.__accepted


def make_question(data):
    """Багшийн маягтаас асуулт үүсгэнэ. Буруу өгөгдөлд ValueError."""
    text = str(data.get("text", "")).strip()[:300]
    if not text:
        raise ValueError("Асуултаа бичнэ үү.")
    category = str(data.get("category") or "").strip()[:40] or "Ерөнхий"
    options = [str(o).strip()[:120] for o in (data.get("options") or [])][:4]
    if len(options) < 2 or not all(options):
        raise ValueError("Дор хаяж 2 хувилбар бөглөнө үү.")
    try:
        answer = int(data.get("answer"))
    except (TypeError, ValueError):
        answer = -1
    if not 0 <= answer < len(options):
        raise ValueError("Зөв хувилбарыг сонгоно уу.")
    return ChoiceQuestion(text, options, answer, category)


# ───────────────────────── Тоглогч ба бүртгэл ─────────────────────────
class Player:
    def __init__(self, name, animal):
        self.name = name
        self.animal = animal
        self.token = secrets.token_urlsafe(12)  # дахин холбогдоход хэрэглэх нууц түлхүүр
        self.sid = None
        self.connected = False


class Roster:
    """Хэн ямар амьтан болохыг тоглоом дуустал нууцална."""
    MAX = 20

    def __init__(self, animals):
        self.__free = list(animals)
        random.shuffle(self.__free)
        self.__owners = {}  # амьтны нэр -> Player
        self.__revealed = False
        self.__lock = threading.Lock()

    def add(self, name):
        with self.__lock:
            if len(self.__owners) >= self.MAX:
                raise ValueError(f"Анги дүүрсэн байна ({self.MAX} сурагч).")
            player = Player(name, self.__free.pop())
            self.__owners[player.animal.name] = player
            return player

    def by_token(self, token):
        return next((p for p in self.__owners.values() if token and p.token == token), None)

    def by_sid(self, sid):
        return next((p for p in self.__owners.values() if p.sid == sid), None)

    def get(self, animal_name):
        return self.__owners.get(animal_name)

    def active_animals(self):
        return [name for name, p in self.__owners.items() if p.connected]

    def reveal(self):
        self.__revealed = True

    def public_view(self, scores):
        return [{"animal": p.animal.to_dict(),
                 "connected": p.connected,
                 "stars": scores.get(name),
                 "name": p.name if self.__revealed else None}
                for name, p in self.__owners.items()]


class ScoreBoard:
    def __init__(self):
        self.__scores = {}

    def register(self, key):
        self.__scores.setdefault(key, 0)

    def add(self, key, delta):
        self.__scores[key] = self.__scores.get(key, 0) + delta
        return self.__scores[key]

    def get(self, key):
        return self.__scores.get(key, 0)

    def winners(self):
        """Хамгийн их одтой (тэнцсэн бол бүгд). Хэн ч од аваагүй бол ялагчгүй."""
        top = max(self.__scores.values(), default=0)
        return [k for k, v in self.__scores.items() if v == top] if top > 0 else []


# ───────────────────────── Тоглоом ─────────────────────────
class Game:
    """Төлөв: idle -> shown (асуулт харагдана) -> open (гар өргөх/хүрд) -> answering -> done | open ... -> over"""
    TIME_LIMIT = 15     # гар өргөх хугацаа
    ANSWER_LIMIT = 15   # эрх авсан сурагчийн хариулах хугацаа
    TIME_RANGE = (3, 600)  # багш гараар оруулах боломжтой хязгаар (сек)

    def __init__(self, questions=()):
        self.__questions = list(questions)
        self.time_limit = self.TIME_LIMIT  # бүх асуултад нэг ижил
        self.answer_limit = self.ANSWER_LIMIT
        self.answer_deadline = 0.0
        self.turn = 0             # эрх олгох бүрт нэмэгдэнэ: хуучин таймер шинэ эрхийг шийдэхгүй
        self.__lock = threading.Lock()
        self.index = -1
        self.state = "idle"
        self.deadline = 0.0
        self.started = 0.0
        self.holder = None        # хариулах эрхтэй амьтны нэр
        self.holder_time = None   # гар өргөсөн хурд (сек)
        self.via_wheel = False
        self.excluded = set()     # энэ асуултад буруу хариулсан амьтад
        self.picks = []           # энэ асуултад сонгосон хувилбарууд: [{"given", "correct"}]
        self.auto = False         # нэг удаа «Эхлүүлэх» дарсны дараа дараагийн асуултууд шууд эхэлнэ

    @property
    def current(self):
        return self.__questions[self.index] if 0 <= self.index < len(self.__questions) else None

    def _open(self):
        self.state = "open"
        self.started = time.time()
        self.deadline = self.started + self.time_limit

    def next_question(self):
        with self.__lock:
            if self.state in ("answering", "over") or self.index + 1 >= len(self.__questions):
                return False
            self.index += 1
            self.holder, self.holder_time, self.via_wheel = None, None, False
            self.excluded, self.picks = set(), []
            if self.auto:
                self._open()
            else:
                self.state = "shown"  # багш «Эхлүүлэх» дартал хүлээнэ
            return True

    def start(self):
        with self.__lock:
            if self.state != "shown":
                return False
            self.auto = True
            self._open()
            return True

    def set_time_limit(self, seconds, answer=False):
        lo, hi = self.TIME_RANGE
        if type(seconds) is not int or not lo <= seconds <= hi:
            return False
        if answer:
            self.answer_limit = seconds
        else:
            self.time_limit = seconds
        return True

    def _give_turn(self, animal, via_wheel):
        self.state, self.holder, self.via_wheel = "answering", animal, via_wheel
        self.turn += 1
        self.answer_deadline = time.time() + self.answer_limit

    def add_question(self, q):
        with self.__lock:
            self.__questions.append(q)

    def update_question(self, i, q):
        """Зөвхөн хараахан тавиагүй асуултыг засна."""
        with self.__lock:
            if self.index < i < len(self.__questions):
                self.__questions[i] = q
                return True
            return False

    def remove_question(self, i):
        """Зөвхөн хараахан тавиагүй асуултыг устгана."""
        with self.__lock:
            if self.index < i < len(self.__questions):
                del self.__questions[i]
                return True
            return False

    def move_question(self, i, j):
        """Тавиагүй хоёр асуултын байрыг солино (↑↓)."""
        with self.__lock:
            n = len(self.__questions)
            if self.index < i < n and self.index < j < n:
                self.__questions[i], self.__questions[j] = self.__questions[j], self.__questions[i]
                return True
            return False

    def question_list(self):
        """Зөвхөн багшид: хариулттай жагсаалт."""
        return [{**q.to_dict(), "answer": q.reveal_answer(), "asked": i <= self.index}
                for i, q in enumerate(self.__questions)]

    def raise_hand(self, animal, now=None):
        """Хамгийн түрүүнд ирсэн хүсэлтийг (timestamp) түгжинэ. Lock нь уралдааныг шийднэ."""
        now = now or time.time()
        with self.__lock:
            if self.state != "open" or animal in self.excluded or now > self.deadline:
                return False
            self._give_turn(animal, False)
            self.holder_time = round(now - self.started, 2)
            return True

    def spin(self, candidates):
        with self.__lock:
            eligible = [a for a in candidates if a not in self.excluded]
            if self.state != "open" or not eligible:
                return None
            self._give_turn(random.choice(eligible), True)
            self.holder_time = None
            return self.holder, eligible

    def judge(self, given=None, verdict=None, who=None, turn=None):
        """Зөв: гар өргөсөн +1, хүрдээр +2. Буруу: 0 (оноо хасахгүй), тухайн асуултаас хасагдана."""
        with self.__lock:
            if self.state != "answering" or (who and who != self.holder) or (turn is not None and turn != self.turn):
                return None
            correct = verdict if verdict is not None else self.current.check_answer(given)
            holder = self.holder
            if isinstance(given, int):
                self.picks.append({"given": given, "correct": bool(correct)})
            if correct:
                delta = 2 if self.via_wheel else 1
                self.current.mark_answered()
                self.state = "done"
            else:
                delta = 0
                self.excluded.add(holder)
                self._open()  # бусад нь дахин time_limit сек гар өргөх боломжтой
            self.holder = None
            return holder, correct, delta

    def end(self):
        self.state = "over"

    def public(self):
        q = self.current
        return {"state": self.state,
                "index": self.index,
                "total": len(self.__questions),
                "time_limit": self.time_limit,
                "answer_limit": self.answer_limit,
                "answer_in": max(0.0, self.answer_deadline - time.time()) if self.state == "answering" else 0,
                "question": q.to_dict() if q else None,
                "deadline_in": max(0.0, self.deadline - time.time()) if self.state == "open" else 0,
                "holder": self.holder,
                "holder_time": self.holder_time,
                "via_wheel": self.via_wheel,
                "excluded": sorted(self.excluded),
                "picks": self.picks,
                "answer": q.reveal_answer() if q and q.is_answered else None}


# ───────────────────────── Анги (өрөө) ─────────────────────────
class Room:
    """Нэг анги: өөрийн бүртгэл, оноо, тоглоомтой. Олон анги зэрэг ажиллана."""

    def __init__(self, code, teacher_key):
        self.code = code
        self.__teacher_key = teacher_key
        self.roster = Roster(create_animals())
        self.scores = ScoreBoard()
        self.game = Game()

    def is_teacher(self, key):
        return secrets.compare_digest(str(key).encode(), self.__teacher_key.encode())

    def join(self, name):
        player = self.roster.add(name)
        self.scores.register(player.animal.name)
        return player

    def raise_hand(self, player):
        return self.game.raise_hand(player.animal.name)

    def spin(self):
        picked = self.game.spin(self.roster.active_animals())
        if not picked:
            return None
        winner, eligible = picked
        return winner, [self.roster.get(a).animal.to_dict() for a in eligible]

    def judge(self, given=None, verdict=None, who=None, turn=None):
        res = self.game.judge(given, verdict, who, turn)
        if not res:
            return None
        animal, correct, delta = res
        return {"animal": animal, "emoji": self.roster.get(animal).animal.emoji,
                "correct": correct, "delta": delta, "stars": self.scores.add(animal, delta)}

    def end(self):
        self.game.end()
        self.roster.reveal()

    def state(self):
        over = self.game.state == "over"
        return {"code": self.code, "max": Roster.MAX, "over": over,
                "players": self.roster.public_view(self.scores),
                "game": self.game.public(),
                "winners": self.scores.winners() if over else []}
