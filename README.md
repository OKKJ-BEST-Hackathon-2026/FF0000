# FF0000 — wspomaganie ewakuacji podczas pożaru

Projekt zespołu FF0000 na hackathon **OKKJ-BEST-Hackathon-2026**.

## Co to robi

Program pomaga w ewakuacji budynku (akademika lub hotelu) podczas pożaru:

1. **Zna budynek.** Na podstawie planu piętra wie, gdzie są pokoje, korytarze, drzwi, klatki schodowe, wyjścia i czujki dymu.
2. **Symuluje pożar.** Liczy, jak rozchodzą się ogień i dym oraz jak poruszają się ludzie.
3. **Wskazuje drogi ucieczki** z każdego pomieszczenia i pokazuje, kto jeszcze nie wyszedł z budynku.
4. **Przygotowuje meldunki dla dowódcy straży.** Co kilkanaście sekund program sam liczy fakty o pożarze: gdzie i kiedy zadziałał pierwszy alarm, w którą stronę idzie dym, gdzie się pali, którędy nie da się przejść i które wyjścia są zablokowane. Z tych faktów układa krótki meldunek według stałego wzoru, jak przez radio. Działa to bez internetu i niczego nie zmyśla. Na razie meldunek nie mówi nic o ludziach.
5. **Pokazuje animację** sytuacji na planie piętra. Służy ona tylko do prezentacji.

> **Uwaga:** to uproszczony model przygotowany na hackathon. Nie jest sprawdzony do użycia w prawdziwym zagrożeniu.

## Jak uruchomić

### 1. Zainstaluj programy (raz)

- **Git**: <https://git-scm.com/downloads>
- **uv**, który sam pobierze odpowiedniego Pythona: <https://docs.astral.sh/uv/getting-started/installation/>
  - Mac (z Homebrew): `brew install uv`
  - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
- **Chrome** (do ekranu prezentacyjnego)

### 2. Pobierz projekt i przygotuj go (raz)

Otwórz terminal (Windows: PowerShell, Mac: Terminal) i wpisuj polecenia po kolei:

```
git clone https://github.com/OKKJ-BEST-Hackathon-2026/FF0000.git
cd FF0000
uv sync
```

Następnie utwórz plik z kluczem:

- Windows: `copy .env.example .env`
- Mac: `cp .env.example .env`

Na razie program nie potrzebuje żadnego klucza, więc plik `.env` może zostać pusty. Klucz (`ANTHROPIC_API_KEY=`) przyda się dopiero, jeśli do meldunków dołączymy sztuczną inteligencję (Claude). **Nigdy nie wysyłaj pliku `.env` ani klucza na GitHuba.**

### 3. Sprawdź, czy wszystko działa

```
uv run pytest
```

Na końcu powinien pojawić się zielony napis `passed` i ani jednego `failed`.

### 4. Uruchom program

```
uv run fireevac
```

Program wczytuje całe IV piętro i symuluje pożar w pokoju 414A. Co 15 sekund pożaru wypisuje meldunek dla dowódcy. Po 10 minutach symulacji sam kończy pracę. Działa w czasie rzeczywistym, więc trwa to naprawdę 10 minut. Wcześniej zatrzymasz go klawiszami **Ctrl+C**.

Na pokaz można go przyspieszyć:

```
uv run fireevac --speed 10
```

`--speed 10` oznacza 10 razy szybciej, czyli 10 minut pożaru w 1 minutę. `--speed 60` mieści całość w około 10 sekund.

Krótka próba, czy wszystko działa (wczytanie budynku, pierwszy meldunek, koniec):

```
uv run fireevac --ticks 2
```

### Gdy coś nie działa

- **Błąd `invalid peer certificate`** (zdarza się w niektórych sieciach): dopisz `--system-certs` do polecenia, np. `uv sync --system-certs` albo `uv run --system-certs pytest`.
- **Inny problem:** skopiuj komunikat błędu i pokaż go zespołowi albo swojemu asystentowi AI.

## Gdzie szukać więcej

- [`docs/roles.md`](docs/roles.md): kto co robi, krok po kroku (dla ludzi).
- [`context.md`](context.md): szczegóły techniczne i zasady pracy (dla agentów AI i programistów).
- [`docs/expert-interview.md`](docs/expert-interview.md): wywiad z ekspertem Państwowej Straży Pożarnej, czyli źródło wymagań.

## Licencja

MIT (plik [`LICENSE`](LICENSE)).
