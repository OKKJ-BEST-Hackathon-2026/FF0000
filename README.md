# FF0000 — wspomaganie ewakuacji podczas pożaru

Projekt zespołu FF0000 na hackathon **OKKJ-BEST-Hackathon-2026**.

## Co to robi

Program pomaga w ewakuacji budynku (akademika lub hotelu) podczas pożaru:

1. **Zna budynek.** Na podstawie planu piętra wie, gdzie są pokoje, korytarze, drzwi, klatki schodowe, wyjścia i czujki dymu.
2. **Symuluje pożar.** Liczy, jak rozchodzą się ogień i dym oraz jak poruszają się ludzie.
3. **Wskazuje drogi ucieczki** z każdego pomieszczenia i pokazuje, kto jeszcze nie wyszedł z budynku.
4. **Przygotowuje meldunki dla dowódcy straży.** Program sam liczy fakty: ilu ludzi zostało i gdzie, czy są substancje niebezpieczne, gdzie się pali, które wyjścia są zablokowane. Sztuczna inteligencja (Claude) zamienia je w krótki meldunek, jak przez radio. Nie może przy tym dopisywać ludzi ani miejsc.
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

Otwórz plik `.env` w zwykłym edytorze tekstu i wpisz swój klucz po `ANTHROPIC_API_KEY=`. Klucz jest potrzebny tylko do meldunków od Claude. **Nigdy nie wysyłaj pliku `.env` ani klucza na GitHuba.**

### 3. Sprawdź, czy wszystko działa

```
uv run pytest
```

Na końcu powinien pojawić się zielony napis `passed` i ani jednego `failed`.

### 4. Uruchom program

```
uv run fireevac --ticks 2
```

To krótka próba: program wczytuje budynek, dwa razy podaje stan pożaru i kończy pracę. Bez `--ticks 2` działa bez końca. Zatrzymujesz go klawiszami **Ctrl+C**.

### Gdy coś nie działa

- **Błąd `invalid peer certificate`** (zdarza się w niektórych sieciach): dopisz `--system-certs` do polecenia, np. `uv sync --system-certs` albo `uv run --system-certs pytest`.
- **Inny problem:** skopiuj komunikat błędu i pokaż go zespołowi albo swojemu asystentowi AI.

## Gdzie szukać więcej

- [`docs/roles.md`](docs/roles.md): kto co robi, krok po kroku (dla ludzi).
- [`context.md`](context.md): szczegóły techniczne i zasady pracy (dla agentów AI i programistów).
- [`docs/expert-interview.md`](docs/expert-interview.md): wywiad z ekspertem Państwowej Straży Pożarnej, czyli źródło wymagań.

## Licencja

MIT (plik [`LICENSE`](LICENSE)).
