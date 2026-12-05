# Kontekst projektu dla agentów

Ten plik opisuje wszystko, co agent (lub nowa osoba w zespole) musi wiedzieć, zanim zacznie pracę nad repozytorium. Przeczytaj go w całości przed pierwszą zmianą.

## 1. Cel

Projekt hackathonowy **OKKJ-BEST-Hackathon-2026 / FF0000**: inteligentny system wspomagania ewakuacji podczas pożaru w budynku.

System:
1. Wczytuje plan piętra (PNG) i zamienia go na model budynku (pomieszczenia, drzwi, klatki schodowe, wyjścia, pojemność pokoi).
2. Symuluje rozprzestrzenianie się ognia i dymu oraz ruch ludzi.
3. Dynamicznie wyznacza bezpieczne trasy ewakuacji i wskazuje osoby, które nie opuściły budynku.
4. Pokazuje animację sytuacji na tle planu budynku (dla sędziów i dla dowódcy straży).
5. Udostępnia dowódcy agenta LLM (Claude), który cyklicznie analizuje aktualny stan i odpowiada na pytania — także głosowo.

Odbiorcy: dowódca akcji ratowniczej (użytkownik docelowy) oraz sędziowie hackathonu (pokaz demo). Zespół jest w większości nietechniczny — rozwiązania mają być proste, czytelne i łatwe do wytłumaczenia.

## 2. Status i sposób pracy

- **Stan obecny:** istnieje tylko szkielet — wszystkie pliki źródłowe są **puste**. Jedyne pliki z treścią: `LICENSE` (MIT), `docs/expert-interview.md`, ten plik.
- Projekt implementujemy **etapami, wspólnie z zespołem**.
- **Zasady obowiązujące każdego agenta:**
  1. **Zanim napiszesz jakikolwiek kod, opisz co i jak chcesz zrobić i poczekaj na akceptację.** Krótka odpowiedź typu „wspólne kontrakty” to wybór tematu, nie zgoda na implementację.
  2. **Minimalizm i brak redundancji.** Każda definicja istnieje w jednym miejscu. Nie dodawaj plików, warstw abstrakcji ani funkcji „na zapas”. Zespół świadomie uprościł strukturę z ~117 do ~40 plików.
  3. **Nie implementuj rozszerzeń** (sekcja 10), dopóki zespół o to nie poprosi.
  4. **Pracuj tylko w plikach swojego modułu** (sekcja 5). Zmiana w `contracts/` wpływa na wszystkich — wymaga uzgodnienia z zespołem.
  5. Nie twórz commitów ani nie wypychaj zmian bez prośby.
  6. Klucz Anthropic API trzyma tylko lokalny plik `.env` (nie jest w repo). Nigdy nie wpisuj kluczy do kodu ani dokumentacji.
  7. Komunikacja z zespołem i dokumentacja: **po polsku**. Identyfikatory w kodzie: po angielsku.

## 3. Technologie

**Uzgodnione:**
| Obszar | Wybór |
|---|---|
| Backend | Python (≥ 3.13), zarządzanie zależnościami: `uv` (`pyproject.toml`, `uv.lock`) |
| Komunikacja modułów | szyna zdarzeń publish/subscribe **w pamięci procesu**, bez dodatkowych usług (brak brokera, bazy, Dockera) |
| Wizualizacja | strona w przeglądarce: animacja na `<canvas>` na tle planu; zwykły HTML/JS bez kroku budowania (bez Node/Reacta) |
| Głos | Web Speech API w przeglądarce (mowa→tekst i tekst→mowa, język polski; najlepiej działa w Chrome, wymaga internetu) |
| LLM | Claude przez Anthropic API (serwer zewnętrzny jest akceptowalny — potwierdził ekspert) |

**Zaproponowane, jeszcze niezatwierdzone** (zapytaj przed użyciem):
- Pydantic v2 do modeli danych (walidacja `building.json`, serializacja do JSON).
- FastAPI + WebSocket jako serwer strony i strumienia snapshotów.
- Czy szyna i pętla symulacji są asynchroniczne (`asyncio`) — do decyzji przy implementacji `bus.py`.
- Biblioteki do przetwarzania obrazu (np. OpenCV) i OCR — do decyzji przy imporcie PNG.

## 4. Architektura

```
                 data/demo/building.json  (lub PNG -> floorplan/importer.py)
                            │
                            ▼
 floorplan ──building.loaded──► [ bus.py: szyna zdarzeń w pamięci ] ◄──chat.request── web
                                     │            ▲          │
                         simulation.tick (snapshot)│          │ simulation.tick, agent.advisory,
                                     ▼            │          ▼ chat.response
                                simulation    agent ──agent.advisory / chat.response──►  web ──WebSocket──► przeglądarka
```

Zasady:
1. **Moduły importują wyłącznie `fireevac.contracts`** (oraz bibliotekę standardową i zewnętrzne biblioteki). Nigdy nie importują siebie nawzajem. Np. `simulation` nie importuje `floorplan`.
2. **Jedynym miejscem, które łączy moduły, jest `main.py`** — tworzy szynę, instancje modułów i rejestruje subskrypcje.
3. **Komunikacja tylko przez zdarzenia na szynie.** Tematy (lista docelowa, nazwy do potwierdzenia w `contracts/events.py`):
   | Temat | Nadawca | Ładunek |
   |---|---|---|
   | `building.loaded` | floorplan | model budynku (+ graf przejść) |
   | `simulation.tick` | simulation | **pełny snapshot** stanu w danej chwili |
   | `agent.advisory` | agent | meldunek / rekomendacja dla dowódcy |
   | `chat.request` | web | pytanie dowódcy (tekst z mowy lub klawiatury) |
   | `chat.response` | agent | odpowiedź agenta |
4. **Jeden pełny snapshot na tick** (ogień, dym, czujki, ludzie, trasy, uwięzieni, statystyki) zamiast osobnych zdarzeń o poszczególnych zjawiskach — wyklucza niespójne dane między modułami.
5. **Agent zawsze pracuje na najnowszym snapshocie** (trzyma ostatni otrzymany), nigdy na zaległych odczytach.
6. **`building.json` to kontrakt między importem a symulacją.** Symulację można rozwijać na ręcznie przygotowanym budynku, zanim zadziała automatyczny odczyt PNG.
7. Architektura ma pozwolić dodać rozszerzenia (sekcja 10) jako nowe pakiety podpięte do szyny — bez przebudowy istniejących modułów.

## 5. Struktura plików i odpowiedzialność

```
FF0000/
├── context.md                # ten plik
├── README.md                 # uruchomienie + kto odpowiada za który moduł
├── pyproject.toml, uv.lock   # zależności (uv)
├── .env.example              # wzór: ANTHROPIC_API_KEY=
├── config.yaml               # parametry symulacji + scenariusz demo
├── data/demo/
│   ├── floor_iv.png          # zdjęcie planu IV piętra (do dodania przez zespół)
│   └── building.json         # model budynku: wynik modułu 1, wejście modułu 2
├── docs/
│   ├── architecture.md       # opis architektury dla ludzi
│   └── expert-interview.md   # wywiad z ekspertem PSP = źródło wymagań domenowych
├── src/fireevac/
│   ├── main.py               # składa moduły i uruchamia całość
│   ├── bus.py                # szyna zdarzeń w pamięci
│   ├── contracts/            # ◆ WSPÓLNE — zmiany tylko po uzgodnieniu z zespołem
│   │   ├── models.py         # wszystkie modele danych
│   │   ├── events.py         # nazwy tematów + koperta zdarzenia
│   │   └── ports.py          # interfejsy modułów
│   ├── floorplan/            # ■ MODUŁ 1a — import planu
│   │   ├── importer.py       # PNG lub ręczny JSON -> model budynku
│   │   └── graph.py          # model budynku -> graf przejść
│   ├── simulation/           # ■ MODUŁ 2 — symulacja
│   │   ├── engine.py         # pętla ticków, snapshot, wykrywanie uwięzionych
│   │   ├── hazards.py        # ogień i dym
│   │   ├── detectors.py      # symulowane czujki SSP (pożar, dym, kierunek dymu)
│   │   ├── crowd.py          # ruch i zachowanie ludzi
│   │   └── routing.py        # trasy ewakuacji z uwzględnieniem zagrożeń
│   ├── agent/                # ■ MODUŁ 3 — agent dla dowódcy
│   │   ├── situation.py      # meldunek liczony w kodzie (bez LLM)
│   │   ├── advisor.py        # cykliczna analiza + obsługa czatu
│   │   ├── llm.py            # klient Claude
│   │   └── prompts.py        # treść promptów
│   └── web/                  # ■ MODUŁ 1b — wizualizacja
│       ├── server.py         # strona, WebSocket ze snapshotami, endpoint czatu
│       └── static/
│           ├── index.html    # animacja + panel dowódcy (jedna strona)
│           ├── app.js        # rysowanie planu, ognia, dymu, ludzi, tras + WebSocket
│           ├── voice.js      # mowa <-> tekst
│           └── style.css
└── tests/                    # po jednym pliku na moduł
    ├── test_contracts.py
    ├── test_floorplan.py
    ├── test_simulation.py
    └── test_agent.py
```

Każdy plik ma jedną, opisaną wyżej odpowiedzialność. Jeśli nowa funkcja nie pasuje do żadnego pliku — zapytaj zespół, zanim dodasz plik.

## 6. Model danych (koncepcja — do zdefiniowania w `contracts/models.py`)

To lista pojęć i pól wynikających z wymagań i wywiadu, a nie gotowy kod. Ostateczny kształt wymaga akceptacji zespołu.

- **Budynek / piętro:** identyfikator, nazwa, piętra; dla piętra — obraz planu i jego skala (piksel→metr), aby animacja mogła rysować na tle zdjęcia.
- **Pomieszczenie:** identyfikator i nazwa z planu (np. „Pokój 414A”), rodzaj (pokój, korytarz, klatka schodowa, kuchnia, magazyn, łazienka, inne), obrys, **pojemność** (liczba w nawiasie na planie), **obciążenie materiałami palnymi**, **substancje niebezpieczne** (wywiad 1.1, 5.3).
- **Drzwi:** łączą dwa pomieszczenia lub pomieszczenie z wyjściem; położenie; czy są przeciwpożarowe.
- **Klatka schodowa i wyjście ewakuacyjne:** gdzie się znajdują, które piętra łączą; czy wyjście jest drożne.
- **Graf przejść:** węzły (pomieszczenia, drzwi, wyjścia) i krawędzie z długością. Graf jest statyczny; zagrożenia zmieniają tylko wagi lub drożność krawędzi w symulacji.
- **Osoba:** położenie, pomieszczenie, status (w pomieszczeniu, w ruchu, ewakuowana, uwięziona), mobilność (np. osoba niepełnosprawna porusza się wolniej), **źródło informacji i pewność** (prognoza symulacji vs sygnał czujnika — wywiad 2.3, 6.2).
- **Stan zagrożeń:** dla każdego pomieszczenia natężenie ognia i gęstość dymu, drożność; opcjonalnie siatka do płynnej animacji.
- **Stan czujek SSP:** które czujki wykryły ogień lub dym, kierunek rozprzestrzeniania się dymu (wywiad 3.1).
- **Snapshot symulacji:** numer ticku, czas symulacji, zagrożenia, czujki, osoby, trasy, statystyki (łącznie / ewakuowani / w budynku / uwięzieni).
- **Meldunek dla dowódcy:** priorytet, treść, pomieszczenia, rekomendowane działania, numer ticku, na którym się opiera.
- **Wiadomość czatu:** pytanie i odpowiedź.

Konwencje (propozycja): metry, sekundy, °C; współrzędne w układzie piętra z początkiem w lewym górnym rogu planu i osią Y w dół (jak na obrazie i w canvasie); dane przekazywane między modułami są niemutowalne.

## 7. Wymagania domenowe (z wywiadu z ekspertem PSP)

Pełny wywiad: `docs/expert-interview.md`. Najważniejsze wnioski:

**Meldunek dla dowódcy** (`agent/situation.py`), w tej kolejności:
1. Czy w budynku są ludzie, ilu i gdzie (w tym uwięzieni).
2. Czy są substancje niebezpieczne.
3. Rozmiar pożaru: ile pomieszczeń objął, czy jest jedno ognisko czy kilka.
4. Czy drogi ewakuacyjne są drożne, czy wyjścia nie są zablokowane.
5. Szacunkowa liczba rot potrzebnych do wstępnego rozeznania.

Fakty liczy zwykły kod; LLM jedynie formułuje je zwięźle i odpowiada na pytania. **Największe ryzyko wskazane przez eksperta: błędne wskazanie lokalizacji ludzi dezorganizuje pracę strażaków.** Agent nie może zmyślać danych — każda informacja o ludziach musi mieć źródło i pewność, a niepewność trzeba wyraźnie komunikować.

**Komunikacja:** werbalna, krótka (jak przez radio). Stąd czat głosowy z dowódcą.

**Dane z instalacji budynkowych (SSP):** lokalizacja pożaru, obecność dymu, kierunek rozprzestrzeniania się dymu. Ekspert uznaje je za wiarygodne (systemy certyfikowane) → `simulation/detectors.py`.

**Dynamika pożaru w hotelu / domu studenckim** (`simulation/hazards.py`, parametry w `config.yaml`):
- pożar rozwija się szybko (duże nagromadzenie materiałów palnych),
- jeśli pożar jest na drodze ewakuacyjnej, po kilku minutach przestaje się ona nadawać do ewakuacji,
- przyspieszają: dopływ powietrza, materiały palne, brak skutecznego oddymiania.

**Zachowanie ludzi** (`simulation/crowd.py`, parametry w `config.yaml`):
- bez wcześniejszych ćwiczeń ludzie zwlekają kilka minut i czekają na potwierdzenie zagrożenia; po ćwiczeniach ewakuują się od razu,
- utrudnienia: zatory na korytarzach i klatkach schodowych, zablokowane wyjścia, nieznajomość budynku, osoby niepełnosprawne.

**Ocena przez ekspertów:** system wykrywania ludzi musi być przetestowany i wiarygodny; każdy sygnał i tak będzie weryfikowany przez strażaków.

Symulacja jest uproszczona (model na siatce / grafie pomieszczeń), nie jest fizycznie dokładnym modelem pożaru — tak należy ją przedstawiać.

## 8. Budynek demo — IV piętro (dom studencki / hotel)

Źródło: zdjęcie tablicy z planem ewakuacji „IV PIĘTRO” (do umieszczenia jako `data/demo/floor_iv.png`). Zdjęcie jest robione pod kątem i zawiera dużo symboli — automatyczne odczytanie jest trudne.

Co widać na planie:
- Budynek w kształcie litery **U**: skrzydło lewe (ukośne), długi korytarz dolny, skrzydło prawe i ukośna część w prawym górnym rogu.
- **Pokoje** opisane jako „Pokój 414A (2)” — numer + litera + pojemność w nawiasie (zwykle 1–3 osoby; jedno duże pomieszczenie z liczbą 10). Numeracja ok. 401–455, pokoje parami A/B.
- Pomieszczenia pomocnicze: kuchnie, magazyny, pomieszczenie gospodarcze.
- **Klatki schodowe** oznaczone m.in. K2, K3, K4; zielone strzałki = kierunki ewakuacji wzdłuż korytarzy do klatek.
- Oznaczenia drzwi przeciwpożarowych (czerwone/niebieskie etykiety przy drzwiach) oraz czerwone symbole sprzętu (gaśnice, hydranty, ręczne ostrzegacze pożarowe).

Strategia: najpierw **ręcznie** opisujemy piętro w `building.json` (z pomocą agenta), cała reszta działa na tym pliku; automatyczny import z PNG robimy na końcu, w zakresie, na jaki starczy czasu.

## 9. Kolejność implementacji

| Krok | Zakres | Pliki |
|---|---|---|
| 1 | Wspólne kontrakty i szyna zdarzeń — po nim zespół może pracować równolegle | `contracts/*`, `bus.py`, `test_contracts.py` |
| 2 | Ręczny opis IV piętra | `data/demo/building.json`, `floorplan/importer.py` (wczytanie JSON), `floorplan/graph.py` |
| 3 | Symulacja | `simulation/*`, `config.yaml` |
| 4 | Animacja w przeglądarce — od tego momentu jest co pokazać | `web/*` |
| 5 | Agent i czat tekstowy | `agent/*` |
| 6 | Głos | `web/static/voice.js` |
| 7 | Automatyczny import z PNG | `floorplan/importer.py` |

Każdy krok: propozycja → akceptacja zespołu → implementacja → testy → sprawdzenie przez zespół.

## 10. Poza zakresem (rozszerzenia na później)

Nie implementować bez prośby zespołu:
- czujniki mmWave (wykrywanie obecności, ruchu, oddechu ludzi),
- spersonalizowane komunikaty głosowe do konkretnych pomieszczeń,
- redundantna instancja zapasowa (failover) na innym komputerze — wymagałaby sieciowej wersji `bus.py`,
- integracja z łącznością radiową i stanowiskiem kierowania,
- monitorowanie zużycia powietrza w aparatach oddechowych.

## 11. Ryzyka i otwarte kwestie

- **Import PNG** — największe ryzyko czasowe; obejście: ręczny `building.json`.
- **Wiarygodność informacji o ludziach** — najpoważniejsze ryzyko wg eksperta; agent nie może zmyślać, musi podawać źródło i pewność.
- **Głos** — Web Speech API działa najlepiej w Chrome i wymaga internetu; na pokazie przygotować awaryjnie czat tekstowy.
- **Klucz API** — każda osoba uruchamiająca agenta potrzebuje własnego `.env`; przygotować tryb bez LLM (np. sam meldunek z `situation.py`) na wypadek braku sieci.
- **Decyzje niezatwierdzone** — patrz sekcja 3.

## 12. Słowniczek

- **Rota** — zespół co najmniej dwóch strażaków działających razem (np. przy przeszukiwaniu pomieszczeń).
- **Dowódca akcji (KDR)** — osoba kierująca działaniami ratowniczymi na miejscu.
- **Stanowisko kierowania** — punkt koordynacji (np. komendy PSP), z którym dowódca łączy się radiowo.
- **SSP** — system sygnalizacji pożarowej (czujki dymu/ciepła, ręczne ostrzegacze, centrala).
- **Droga ewakuacyjna** — korytarze i klatki schodowe prowadzące do wyjścia; „drożna” = da się nią bezpiecznie przejść.
- **Snapshot** — pełny stan symulacji w jednej chwili (ticku).
- **Tick** — jeden krok czasowy symulacji.
