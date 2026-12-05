# Kontekst projektu dla agentów

Ten plik opisuje wszystko, co agent AI (lub nowa osoba w zespole) musi wiedzieć przed pracą nad repozytorium. **Przeczytaj go w całości przed pierwszą zmianą.**

## 1. Cel

Projekt hackathonowy **OKKJ-BEST-Hackathon-2026 / FF0000**: inteligentny system wspomagania ewakuacji podczas pożaru w budynku (dom studencki / hotel).

System:
1. Wczytuje plan piętra i zamienia go na model budynku (pomieszczenia, drzwi, klatki schodowe, wyjścia, pojemność pokoi, czujki).
2. Symuluje rozprzestrzenianie się ognia i dymu oraz ruch ludzi.
3. Dynamicznie wyznacza trasy ewakuacji i wskazuje osoby, które nie opuściły budynku.
4. Pokazuje animację sytuacji na tle planu (dla sędziów i dowódcy straży).
5. Udostępnia dowódcy agenta, który cyklicznie analizuje aktualny stan i przygotowuje meldunki. **Na razie meldunek układa szablon (bez LLM)**; Claude można dołączyć później, gdy meldunki z szablonu okażą się za długie (sekcja 8). Komunikacja ze strażą odbywa się przez radio; ekran (animacja + panel) służy wyłącznie do prezentacji. Szczegóły ekranu i przekazywania meldunków — do decyzji zespołu (sekcja 5).

Odbiorcy: dowódca akcji ratowniczej (docelowo) i sędziowie hackathonu (demo). **Zespół jest w większości nietechniczny** — tłumacz prostymi słowami, proponuj proste rozwiązania.

> Symulacja to uproszczony model. Nie jest zweryfikowana do użycia w realnym zagrożeniu i tak należy ją przedstawiać.

## 2. Status

- **Fundament jest gotowy** (wspólne kontrakty, szyna zdarzeń, konfiguracja, przykładowe dane, testy — 23 testy przechodzą).
- **Moduły (floorplan, simulation, web) są puste** — każdy realizuje jego właściciel (sekcja 5).
- Agent: gotowy meldunek w **wersji podstawowej — tylko pożar, bez ludzi**: fakty (`agent/situation.py`) + tekst z szablonu (`agent/advisor.py`), wysyłany co `agent.interval_s` z `main.py` (sekcja 8).
- `README.md` uzupełniony (opis projektu i instrukcja uruchomienia).

## 3. Zasady dla każdego agenta

1. **Zanim napiszesz kod, opisz, co i jak chcesz zrobić, i poczekaj na zgodę** swojej osoby. Pracuj małymi krokami: opis → zgoda → kod → test → pokazanie wyniku.
2. **Pracuj tylko w plikach swojego modułu** (sekcja 5). Nie „poprawiaj przy okazji” cudzych plików.
3. **Nie zmieniaj fundamentu**: `src/fireevac/contracts/*`, `bus.py`, `main.py`, `pyproject.toml`, `uv.lock`, wspólna część `config.yaml`. Potrzebujesz nowego pola, tematu zdarzenia albo biblioteki → powiedz swojej osobie, ona zgłasza to koordynatorowi (A).
4. **Minimalizm, brak redundancji.** Każda definicja istnieje w jednym miejscu. Nie twórz własnych kopii modeli danych — importuj je z `fireevac.contracts`. Nie dodawaj plików, warstw ani funkcji „na zapas”; nowy plik tylko po zgodzie.
5. **Nie implementuj rozszerzeń** (sekcja 12) bez prośby zespołu.
6. **Testy:** po każdej zmianie uruchom `uv run pytest`. Wszystkie testy (także cudze) muszą przechodzić. Uruchamiaj polecenia pojedynczo i krótko — nie łącz wielu kroków w jedno polecenie.
7. **Git:** nie twórz commitów i nie wypychaj zmian bez prośby. Przed pracą pobierz zmiany innych (`git pull`). Zapisuj tylko pliki swojego modułu.
8. **Sekrety:** klucz Anthropic API tylko w lokalnym `.env` (nie jest w repo). Nigdy nie wpisuj kluczy do kodu ani dokumentacji.
9. Komunikacja i dokumentacja **po polsku**, identyfikatory w kodzie **po angielsku**.

## 4. Instalacja i uruchomienie

Wymagane: Git, [uv](https://docs.astral.sh/uv/) (sam pobierze Pythona 3.13), Chrome (do ekranu prezentacyjnego).

```powershell
git clone https://github.com/OKKJ-BEST-Hackathon-2026/FF0000.git
cd FF0000
uv sync                      # przy błędzie certyfikatu: uv sync --system-certs
copy .env.example .env       # i wpisz ANTHROPIC_API_KEY (potrzebny tylko agentowi)
uv run pytest                # oczekiwany wynik: wszystkie testy "passed"
uv run fireevac              # uruchomienie (Ctrl+C kończy); --ticks 2 = krótka próba
```

Jeśli `uv` zgłasza `invalid peer certificate`, dodawaj `--system-certs` do poleceń `uv` (np. `uv run --system-certs pytest`).

Na etapie fundamentu `uv run fireevac` wczytuje budynek i co sekundę nadaje na szynę przykładowy stan pożaru, a w konsoli widać przepływ zdarzeń.

## 5. Podział ról

| Osoba | Rola | Pliki (tylko te zmienia) | Co ma udostępnić |
|---|---|---|---|
| **A** | Koordynator + agent dla dowódcy | `contracts/*`, `bus.py`, `main.py`, `pyproject.toml`, `uv.lock`, `README.md`, `context.md`, wspólna część i sekcja `agent` w `config.yaml`, `agent/*`, `tests/test_contracts.py`, `tests/test_bus.py`, `tests/test_agent.py` | klasa `ReportAdvisor` w `agent/advisor.py` (interfejs `Advisor`); łączenie modułów w `main.py` |
| **B** | Budynek | `data/demo/building.json`, obraz planu w `data/demo/`, `floorplan/*`, `tests/test_floorplan.py` | klasa `JsonBuildingLoader` w `floorplan/importer.py` (interfejs `BuildingLoader`); kompletny opis IV piętra |
| **C1** | Symulacja: ogień, dym, czujki + silnik | `simulation/hazards.py`, `simulation/detectors.py`, `simulation/engine.py`, `simulation.tick_s`, `simulation.fire`, `simulation.smoke` w `config.yaml`, część „zagrożenie” w `tests/test_simulation.py` | klasa `Engine` w `simulation/engine.py` (interfejs `SimulationEngine`) |
| **C2** | Symulacja: drogi ewakuacji, ruch ludzi | `simulation/routing.py`, `simulation/crowd.py`, `simulation.people`, `simulation.routing` w `config.yaml`, część „ludzie i drogi” w `tests/test_simulation.py` | funkcje `compute_routes` i `move_people` (nazwy do potwierdzenia z C1), wywoływane przez `Engine` |
| **D** | Ekran prezentacyjny — **WSTRZYMANE** | `web/*`, sekcja `web` w `config.yaml` | do decyzji zespołu (patrz niżej) |

**Wstrzymane do decyzji zespołu (nie implementować):**
- ekran (`web/`) — potrzebny wyłącznie do prezentacji; kto i kiedy go robi,
- czat i głos — **nie budujemy rozmowy ze stroną** (ani tekstowej, ani głosowej); komunikacja ze strażą odbywa się przez radio,
- czy i jak dowódca zadaje agentowi pytania (`Advisor.answer`, tematy `chat.*` zostają w kontraktach, ale nie są implementowane),
- jak meldunki trafiają do straży przez radio.

Nazwy klas i funkcji z ostatniej kolumny są ustalone — dzięki nim A podłączy moduł w `main.py` bez zmian w module.

**Plan pracy każdej osoby krok po kroku (z punktami „Jak sprawdzić”): `docs/roles.md`.** Agent pracuje według kroków swojej osoby z tego pliku.

### Tekst startowy dla agenta

Każda osoba zaczyna rozmowę ze swoim agentem od:

> Przeczytaj plik `context.md` i `docs/roles.md`. Jestem osobą **[A/B/C1/C2]** i odpowiadam za **[moduł]**. Nie jestem osobą techniczną — tłumacz prostymi słowami. Zanim napiszesz kod, opisz mi, co chcesz zrobić, i poczekaj na moją zgodę. Zmieniaj tylko pliki mojego modułu.

### Rytm pracy zespołu

- Przed pracą: `git pull`. Po każdym działającym kroku: zapis i wysłanie zmian (tylko własne pliki).
- Co 1–2 godziny 5-minutowe spotkanie: co działa, co blokuje, czego potrzebujesz od innych.
- Łączenie modułów robi A, możliwie wcześnie (budynek + symulacja + animacja jako pierwszy pokaz).

## 6. Technologie (uzgodnione)

| Obszar | Wybór | Dlaczego |
|---|---|---|
| Język | Python ≥ 3.13, zależności przez `uv` (`pyproject.toml` + `uv.lock` = identyczne wersje u wszystkich) | prostota, jeden język backendu |
| Modele danych | Pydantic v2 | walidacja JSON z czytelnymi błędami, serializacja dla przeglądarki |
| Komunikacja modułów | własna szyna zdarzeń w pamięci (`bus.py`), asyncio | bez dodatkowych usług; łatwa wymiana na wersję sieciową |
| Serwer | FastAPI + uvicorn (WebSocket) | ekran prezentacyjny, strumień stanów (wstrzymane do decyzji) |
| Frontend | zwykły HTML/JS + `<canvas>`, bez kroku budowania | brak Node/Reacta |
| Głos | — | rozmowa ze stroną nie jest budowana; sposób przekazania meldunków przez radio do decyzji |
| LLM | Claude przez bibliotekę `anthropic`; model w `config.yaml` → `agent.model` — **na razie nieużywany** (meldunek z szablonu) | serwer zewnętrzny akceptowalny (wywiad 4.1); szablon działa bez internetu i niczego nie zmyśla |
| Trasy | `networkx` (graf pomieszczeń) | gotowe algorytmy najkrótszej ścieżki |
| Konfiguracja | `config.yaml` (`pyyaml`), sekrety w `.env` (`python-dotenv`) | |
| Testy i styl | `pytest`, `pytest-asyncio`, `httpx`, `ruff` | |

**Logika modułów jest synchroniczna** (zwykłe funkcje: krok symulacji, meldunek, wczytanie budynku). **Asynchroniczne są tylko**: szyna, serwer i wywołania Claude — dzięki temu wolna odpowiedź LLM nie zatrzymuje symulacji ani animacji.

Biblioteki do odczytu PNG (OpenCV, OCR) dojdą dopiero przy automatycznym imporcie planu — dodaje je A.

## 7. Architektura

```
config.yaml ──► main.py ── tworzy szynę i łączy moduły (jedyne miejsce, gdzie moduły się spotykają)
                  │
  floorplan.JsonBuildingLoader.load() ──► Building ──[building.loaded]──► web
                  │
  simulation.Engine.reset() / step() co tick_s ──► SimulationSnapshot ──[simulation.tick]──► web, agent
                  │
  agent.ReportAdvisor.assess() co interval_s ──► Advisory ──[agent.advisory]──► web
  (wstrzymane) web ──[chat.request]──► main ──► agent.ReportAdvisor.answer() ──[chat.response]──► web
                  │
  (wstrzymane) web.create_app(bus) ── WebSocket ──► przeglądarka (ekran prezentacyjny: animacja, meldunki)
```

Zasady:
1. **Moduły importują tylko `fireevac.contracts`** (i biblioteki zewnętrzne). Nigdy siebie nawzajem ani `bus.py`/`main.py`.
2. **Moduły floorplan, simulation, agent nie znają szyny** — to zwykłe klasy z metodami. Pętle czasu i obsługę zdarzeń dla nich prowadzi `main.py` (A). Tylko `web` dostaje szynę (`create_app(bus)`), bo jest „na styku” z przeglądarką.
3. **Jeden pełny snapshot na tick** zamiast osobnych zdarzeń o ogniu, dymie i trasach — wyklucza niespójne dane.
4. **Budynek nie jest w snapshocie** (jest stały, nadawany raz w `building.loaded`). Web musi zapamiętać budynek i ostatni snapshot dla przeglądarek łączących się później. `main.py` tworzy aplikację web przed nadaniem `building.loaded`.
5. **Agent zawsze pracuje na najnowszym snapshocie.**

## 8. Wspólne kontrakty (`src/fireevac/contracts/`)

### Zasady modeli (`models.py`)
- Modele są **niemutowalne** — nowa wersja przez `obj.model_copy(update={...})`. Symulacja trzyma własny, zmienny stan wewnętrzny i co tick tworzy z niego nowy snapshot.
- **Nieznane pole = błąd** (literówki w JSON wykrywane od razu).
- **Współrzędne = piksele planu piętra** (początek w lewym górnym rogu, oś Y w dół). Metry = piksele × `Floor.meters_per_pixel`. Czas w sekundach od początku pożaru, temperatura w °C. Wartości 0–1 (`Fraction`): ogień, dym, pewność.
- Odczyt/zapis plików: `read_json(path, Model)` i `write_json(path, obj)` — zawsze UTF-8.
- Zmiany kontraktów tylko przez A: nowe pola wyłącznie opcjonalne (z domyślną wartością); zmiana łamiąca dane = podbicie `SCHEMA_VERSION` i informacja dla zespołu.

### Budynek (dane stałe)
| Model | Pola | Uwagi |
|---|---|---|
| `Building` | `schema_version`, `id`, `name`, `floors`, `rooms`, `doors`, `detectors` | sam sprawdza: unikalne id, poprawne odwołania, ≥1 wyjście. Pomocnicze: `room(id)`, `door(id)`, `doors_between(a, b)` |
| `Floor` | `id`, `name`, `level`, `image`, `width_px`, `height_px`, `meters_per_pixel` | `image` = ścieżka do obrazu planu (może być `null`) |
| `Room` | `id`, `name`, `floor_id`, `kind`, `outline` (≥3 `Point`), `capacity`, `fuel_load`, `hazardous_materials`, `is_exit` | `kind`: room, corridor, stairwell, kitchen, bathroom, storage, technical, other; `fuel_load`: low/medium/high; `is_exit` = dotarcie tu oznacza ewakuację (np. klatka schodowa) |
| `Door` | `id`, `room_ids` (para), `position`, `kind`, `width_m` | `kind`: door, fire_door, opening (otwarte przejście) |
| `Detector` | `id`, `room_id`, `kind`, `position` | czujki SSP: smoke, heat, manual_call_point |

Długie korytarze dzielimy na odcinki (osobne `Room` typu corridor) połączone przejściami `opening` — daje to dokładniejszy obraz dymu i ruchu ludzi.

### Scenariusz (wejście symulacji, z `config.yaml`)
`Scenario`: `name`, `fire_origin_room_ids`, `people` (lista `PeopleGroup`: `room_id`, `count`, `mobility`; pusta = pokoje pełne wg pojemności), `blocked_door_ids`, `drills_done`, `duration_s`. Metoda `validate_against(building)`.

### Stan symulacji (co tick)
| Model | Pola | Uwagi |
|---|---|---|
| `SimulationSnapshot` | `schema_version`, `building_id`, `tick`, `time_s`, `status` (running/finished), `rooms`, `doors`, `detectors`, `people`, `routes` | podaje stan **każdego** pomieszczenia, drzwi i czujki. Metoda `validate_against(building)` sprawdza odwołania i ciągłość tras |
| `RoomState` | `room_id`, `fire`, `smoke`, `temperature_c`, `passable` | |
| `DoorState` | `door_id`, `is_open`, `is_blocked` | `is_blocked` = np. zastawione wyjście |
| `DetectorState` | `detector_id`, `triggered`, `triggered_at_s` | kolejność zadziałania czujek = kierunek dymu |
| `Person` | `id`, `room_id`, `position`, `status`, `mobility`, `source`, `confidence` | `status`: unaware, evacuating, evacuated, trapped, incapacitated; `room_id` = `null` tylko gdy evacuated; `source`: simulation/sensor/manual |
| `Route` | `from_room_id`, `path`, `exit_room_id`, `length_m`, `safe` | zalecana trasa **z pomieszczenia**; `path` od startu do wyjścia, kolejne pomieszczenia muszą mieć przejście |

Statystyki (ilu ewakuowanych itp.) **nie są przechowywane** — liczy się je z listy osób.

### Meldunki i czat (czat wstrzymany — modele zostają, nie implementować)
| Model | Pola |
|---|---|
| `SituationReport` | `people_in_building` (`None` = nie wiadomo), `people_trapped` (lista `RoomCount`), `hazardous_materials` (lista `HazardousMaterial`), `seconds_since_first_alarm` (`None` = brak alarmu), `alarm_order_room_ids` (czujki dymu/ciepła w kolejności zadziałania = kierunek dymu), `rooms_on_fire`, `fire_seats`, `blocked_exits`, `open_exits`, `impassable_rooms`, `recommended_teams` (`None` = nie wiadomo) |
| `Advisory` | `id`, `created_at`, `based_on_tick`, `priority` (info/warning/critical), `title`, `text`, `room_ids`, `actions`, `situation` |
| `ChatRequest` | `id`, `created_at`, `text` |
| `ChatResponse` | `id`, `created_at`, `request_id`, `text`, `based_on_tick` |

**`SituationReport` liczy kod (`agent/situation.py`), nie LLM.** Tekst układa szablon w `agent/advisor.py` (`render_report`); jeśli później dojdzie LLM, dostanie tylko te fakty i będzie je jedynie formułował — nie może dopisywać ludzi ani lokalizacji (największe ryzyko wg eksperta, wywiad 6.2).

**Wersja podstawowa (decyzja zespołu):** meldunek opisuje tylko pożar — `build_situation_report(building, snapshot)` wypełnia czas od pierwszego alarmu (dowolna czujka, także ręczny ostrzegacz), kolejność alarmów (tylko czujki dymu/ciepła — ręczny ostrzegacz wskazuje człowieka, nie dym), pomieszczenia w ogniu, liczbę ognisk (płonące pomieszczenia połączone przejściem = jedno ognisko), zablokowane wyjścia (wszystkie drzwi zablokowane albo wyjście nieprzejezdne), drożne wyjścia i nieprzejezdne pomieszczenia. **Nie podaje ludzi, rot ani substancji niebezpiecznych** (`people_in_building` i `recommended_teams` = `None`, listy puste) — meldunek mówi wprost „brak danych o ludziach”.

### Zdarzenia (`events.py`)
| Temat (`Topic`) | Dane (`payload`) | Nadawca → odbiorcy |
|---|---|---|
| `building.loaded` | `Building` | main → web |
| `simulation.tick` | `SimulationSnapshot` | main (z `Engine`) → web, agent |
| `agent.advisory` | `Advisory` | main (z `ReportAdvisor`) → web |
| `chat.request` | `ChatRequest` | web → main/agent |
| `chat.response` | `ChatResponse` | main (z `ReportAdvisor`) → web |

Koperta: `Event(topic=..., source="nazwa-modułu", payload=...)` (+ automatyczne `id`, `created_at`). Zły typ danych dla tematu = błąd. Zdarzenie zapisuje się do JSON i odczytuje z powrotem (`Event.model_validate_json`).

### Interfejsy (`ports.py`)
| Interfejs | Metody | Implementacja |
|---|---|---|
| `EventBus` | `async publish(event)`, `subscribe(topic, handler) -> unsubscribe` | `bus.InMemoryEventBus` |
| `BuildingLoader` | `load(path) -> Building` | `floorplan.importer.JsonBuildingLoader` (B) |
| `SimulationEngine` | `reset(building, scenario, settings) -> SimulationSnapshot`, `step() -> SimulationSnapshot` | `simulation.engine.Engine` (C1, wywołuje części C2); `settings` = sekcja `simulation` z `config.yaml` |
| `Advisor` | `async assess(building, snapshot) -> Advisory`, `async answer(building, snapshot, request) -> ChatResponse` | `agent.advisor.ReportAdvisor` (A) |

## 9. Szyna zdarzeń (`bus.py`)

- `InMemoryEventBus`: `subscribe(Topic.X, handler)` rejestruje **asynchroniczną** funkcję `async def handler(event: Event) -> None`; `await bus.publish(event)` nadaje.
- Każdy odbiorca ma własną kolejkę: nadawca nie czeka, kolejność jest zachowana, błąd odbiorcy jest zapisywany w logu i nie psuje innych.
- **Obsługa zdarzenia ma być szybka** (zapamiętaj dane, odpowiedz). Dłuższą pracę (np. wywołanie Claude) uruchamiaj osobno.
- W testach: `await bus.drain()` czeka na obsłużenie wszystkich zdarzeń, `await bus.close()` sprząta.

## 10. Konfiguracja (`config.yaml`)

| Sekcja | Właściciel | Zawartość |
|---|---|---|
| `building`, `example_snapshot`, `scenario` | A | ścieżki do danych, scenariusz demo (pożar w 414A, zastawione drzwi `D-K3`) |
| `simulation` | C | parametry symulacji, np. `tick_s` |
| `agent` | A | `model` (Claude), `interval_s` |
| `web` | D | `host`, `port` |

Każdy moduł sam sprawdza swoją sekcję (najlepiej własnym modelem Pydantic w swoim module). Parametry wynikające z wywiadu (tempo rozwoju pożaru, opóźnienie reakcji ludzi, prędkość osób o ograniczonej mobilności) trafiają do sekcji `simulation`.

## 11. Przykładowe dane (`data/demo/`)

- **`building.json`** — fragment IV piętra przy klatce K2: 16 pomieszczeń (kuchnia, pokoje 412A–416B, 3 odcinki korytarza `KOR-1..3`, klatki `K2` i `K3` jako wyjścia), 15 przejść, 6 czujek, przykładowa substancja niebezpieczna w kuchni. Współrzędne są **tymczasowe** (układ uproszczony, 20 px = 1 m) — B zastąpi je współrzędnymi z wyprostowanego obrazu planu i rozbuduje plik do całego piętra. Pojemności odczytane ze zdjęcia, do weryfikacji.
- **`snapshot_example.json`** — stan po 120 s pożaru w 414A: ogień w 414A, gęsty dym w `KOR-2` (nieprzejezdny), słabszy dalej; 5 zadziałanych czujek; 10 osób (3 ewakuowane, 1 nieprzytomna w 414A, 1 uwięziona o ograniczonej mobilności w 416B, 3 jeszcze niereagujące, 2 w trakcie ewakuacji); zablokowane wyjście do K3; trasy z każdego pomieszczenia. Służy D (animacja) i A (meldunek) do pracy bez symulacji — **to także wzór formatu JSON dla przeglądarki**.

Po każdej zmianie tych plików `uv run pytest` sprawdza ich zgodność z kontraktami.

## 12. Wymagania domenowe (z wywiadu z ekspertem PSP)

Pełny wywiad: `docs/expert-interview.md`.

**Meldunek dla dowódcy** w kolejności: (1) czy są ludzie, ilu i gdzie (w tym uwięzieni); (2) substancje niebezpieczne; (3) rozmiar pożaru — ile pomieszczeń, ile ognisk; (4) drożność dróg i wyjść ewakuacyjnych; (5) szacowana liczba rot do rozpoznania. Komunikacja krótka i werbalna (jak przez radio).

**Dane z SSP** (lokalizacja pożaru, dym, kierunek dymu) są wiarygodne → `simulation/detectors.py`.

**Dynamika pożaru w hotelu/akademiku:** szybki rozwój (dużo materiałów palnych); droga ewakuacyjna z pożarem przestaje się nadawać po kilku minutach; przyspieszają: dopływ powietrza, materiały palne, brak oddymiania.

**Zachowanie ludzi:** bez ćwiczeń ludzie zwlekają kilka minut i czekają na potwierdzenie zagrożenia; utrudnienia: zatory na korytarzach i klatkach, zablokowane wyjścia, nieznajomość budynku, osoby niepełnosprawne.

**Ryzyko nr 1:** błędne wskazanie lokalizacji ludzi dezorganizuje pracę strażaków → informacja o osobie zawsze ma źródło i pewność; agent nie zmyśla.

## 13. Kolejność prac

| Krok | Zakres | Kto |
|---|---|---|
| ✅ 1 | Fundament: kontrakty, szyna, konfiguracja, dane przykładowe, testy | A |
| 2 | Pełny opis IV piętra w `building.json` + `JsonBuildingLoader` | B |
| 3a | Symulacja: ogień, dym, czujki + silnik `Engine` | C1 |
| 3b | Symulacja: drogi ewakuacji i ruch ludzi | C2 |
| 4 | Meldunek z faktów (`situation.py`) + tekst z szablonu (`ReportAdvisor.assess`) | A |
| 5 | Automatyczny import planu z PNG (jeśli starczy czasu) | B |
| — | Ekran prezentacyjny, przekazywanie meldunków przez radio, ewentualne pytania dowódcy | **wstrzymane do decyzji** |

Kroki 2–4 idą **równolegle** od razu po fundamencie. A łączy moduły w `main.py`, gdy są gotowe. Szczegółowe kroki każdej osoby: `docs/roles.md`.

## 14. Poza zakresem (rozszerzenia na później)

Nie implementować bez prośby zespołu: czujniki mmWave, spersonalizowane komunikaty głosowe do pomieszczeń, instancja zapasowa (failover), integracja z radiem i stanowiskiem kierowania, monitorowanie powietrza w aparatach oddechowych.

Architektura jest na nie przygotowana: nowy moduł podpina się do szyny (`Person.source = sensor` i `confidence` dla mmWave, `Route` per pomieszczenie dla komunikatów, zdarzenia serializowalne do JSON dla sieciowej szyny przy failover).

## 15. Ryzyka

- **Import PNG** — trudny (zdjęcie pod kątem, dużo symboli); obejście: ręczny `building.json`.
- **Wiarygodność informacji o ludziach** — patrz sekcja 12.
- **Ekran prezentacyjny wstrzymany** — to jedyne, co zobaczą sędziowie; decyzja i start prac najpóźniej w połowie czasu.
- **Brak sieci / klucza API** — meldunek z `situation.py` musi działać bez LLM.
- **Zmiana obrazu planu** po opisaniu budynku wymaga poprawy współrzędnych — B ustala obraz na początku i go nie zmienia.

## 16. Słowniczek

- **Rota** — zespół co najmniej dwóch strażaków działających razem.
- **Dowódca akcji** — osoba kierująca działaniami ratowniczymi na miejscu.
- **Stanowisko kierowania** — punkt koordynacji PSP, z którym dowódca łączy się radiowo.
- **SSP** — system sygnalizacji pożarowej (czujki dymu/ciepła, ręczne ostrzegacze, centrala).
- **Droga ewakuacyjna** — korytarze i klatki prowadzące do wyjścia; „drożna” = da się nią bezpiecznie przejść.
- **Snapshot** — pełny stan symulacji w jednej chwili; **tick** — jeden krok czasu symulacji.
- **Szyna zdarzeń** — wewnętrzne „radio”, przez które moduły wymieniają informacje.
- **Kontrakt** — wspólna definicja danych lub interfejsu, której wszyscy przestrzegają.
