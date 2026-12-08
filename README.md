# Асуулт хариулт

Ангийн сурагчид утас/компьютероосоо холбогдож тоглох бодит хугацааны асуултын тоглоом (Flask + Flask-SocketIO).

## Хавтасны бүтэц
```
quizgame/
├── app.py              # Flask сервер, Socket.IO үйл явдлууд
├── models.py           # OOP: Animal, Bird, LandAnimal, WaterAnimal, Question, ChoiceQuestion,
│                       #      TextQuestion, Player, Roster, ScoreBoard, Game, Room
├── tests.py            # python tests.py — дүрэм ба socket урсгалын шалгалт
├── requirements.txt
├── Procfile            # эхлүүлэх команд
├── templates/
│   ├── base.html       # тэнгэр, үүл, socket.io, confetti
│   ├── index.html      # «Шинэ анги үүсгэх»
│   ├── teacher.html    # проектор: бөмбөлөг, асуулт, таймер, хүрд, QR, оноо
│   └── student.html    # утас: амьтан, нэр, од, A–D хариулт
└── static/style.css
```

## OOP шаардлагын байршил (models.py)
| Ойлголт | Хаана |
|---|---|
| Class | `Animal, Question, Player, Roster, ScoreBoard, Game, Room` |
| Object | `create_animals()` → `Bird / LandAnimal / WaterAnimal` объектууд |
| Encapsulation | `Question.__answer, __is_answered`, `ScoreBoard.__scores`, `Roster.__owners, __revealed`, `Room.__teacher_key` |
| Inheritance | `Bird, LandAnimal, WaterAnimal(Animal)`, `ChoiceQuestion, TextQuestion(Question)` |
| Polymorphism | `move()` — нисэх/алхах/сэлэх; `check_answer()` — индекс / бичвэр харьцуулах |

## Локал ажиллуулах
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tests.py      # шалгалт
.venv/bin/python app.py        # http://localhost:5000
```
Утаснаас турших бол `ngrok http 5000` ажиллуулж, гарсан https хаягаар нээнэ.

## Render.com дээр байршуулах
1. Төслийг GitHub руу push хийнэ.
2. Render → **New → Web Service** → репогоо сонгоно.
3. Runtime: **Python**, Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn -w 1 --threads 100 --bind 0.0.0.0:$PORT app:app`
5. Deploy → `https://<нэр>.onrender.com` хаягаар орно.

> ⚠️ Заавал **1 worker** (`-w 1`): ангиуд серверийн санах ойд хадгалагдана. Сервер дахин асахад (Render free 15 мин идэвхгүй бол унтдаг) ангиуд устна — хичээлийн өмнө сайтаа нэг нээж сэрээнэ үү.

## Тоглох
1. Багш **Шинэ анги үүсгэх** → проектор дээр QR код, «Линк хуулах» гарна.
2. Багш «Асуулт үүсгэх» → «Асуулт удирдах» цонх: зүүн талд сангийн фолдерууд, голд фолдерын асуултууд (хайх, ✎ засах, 🗑 устгах, «+ Ангид нэмэх» / «+ Бүгдийг ангид нэмэх»), баруун талд «Энэ ангийн асуултууд» (↑↓ дараалал, Хасах) ба «+ Шинэ асуулт» (фолдер сонгох, асуулт, A–D, зөвийн үсгийг дарна; «Хадгалаад энэ ангид шууд нэмэх»). Сан энэ хөтчид хадгалагдана. Олноор нь: «Excel загвар» → `asuult-zagvar.xlsx` (Ангилал | Асуулт | A | B | C | D | Зөв) бөглөөд «Excel оруулах». Хариултууд зөвхөн багшид харагдана.
3. Оролцогчид QR уншуулж/линкээр орж нэрээ бичнэ → санамсаргүй амьтан оноогдоно (нэр нууц).
4. **Тоглоом эхлүүлэх** → асуулт бүх дэлгэцэд харагдана. Гар өргөх байхгүй: багш **Хүрд эргүүлэх** дарж хариулах сурагчийг санамсаргүй сонгоно (холболттой, хасагдаагүй амьтдаас).
5. Сонгогдсон сурагч утсан дээрээ A–D сонгоно — сервер шалгаж, зөв бол ногоон, буруу бол улаан. «Хариулах хугацаа» (анхдагч 15 сек, жагсаалтаас эсвэл гараар 3–600 сек) дотор хариулаагүй бол буруу.
6. Зөв → +1★, дараагийн асуулт руу автоматаар шилжинэ (дүнг 4 сек харуулна). Буруу → оноо хасахгүй, багш **дахин нэг удаа** хүрд эргүүлж өөр сурагчаас асууна. 2 дахь нь ч буруу бол зөв хариулт харагдаад дараагийн асуулт руу шилжинэ.
7. **Дуусгах** → бүх нэр ил болж ялагч зарлагдана.
