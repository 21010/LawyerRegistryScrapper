# Scraper Rejestru Adwokatów

>Projekt realizowany w ramach przedmiotu "Zaawansowane programowanie w Pythonie" na studiach `Inżynieria Uczenia Maszynowego i Sztucznej Inteligencji` SGGW Warszawa

> Autor: Grzegorz Zioło

## Opis projektu
Jest to asynchroniczny scraper danych, służący do pobierania informacji o adwokatach z serwisu [rejestradwokatow.pl](https://www.rejestradwokatow.pl).

Aplikacja pozwala na automatyczne pobieranie szczegółowych danych o adwokatach, takich jak:
- Imię i nazwisko
- Numer wpisu (licencja)
- Status (np. wykonujący zawód)
- Izba adwokacka
- Dane kontaktowe (email, telefon)
- Adres kancelarii

Projekt został zaprojektowany z naciskiem na wydajność (asynchroniczność) oraz czystość kodu (zasady SOLID).

## Architektura i Technologie

Projekt wykorzystuje:

*   **Asynchroniczność (`asyncio`, `aiohttp`):**
    *   Zastosowano wzorzec **Producent-Konsument**. Producent pobiera listy adwokatów (paginacja) i kolejkuje znalezione profile. 
        Konsumenci równolegle pobierają i parsują szczegóły profili.
    *   Mechanizm `asyncio.Semaphore` kontroluje liczbę jednoczesnych zapytań, aby nie przeciążyć serwera docelowego.
*   **Parsowanie (`BeautifulSoup4`):**
    *   Wydajne wyciąganie danych z kodu HTML.
    *   Obsługa specyficznych przypadków, takich jak ukryte adresy e-mail (atrybuty `data-ea`/`data-eb`).
*   **SOLID:**
    *   Kod jest podzielony na moduły zgodnie z zasadą pojedynczej odpowiedzialności (Single Responsibility Principle).
    *   Zastosowano interfejsy (`ILawyerRepository`, `ILawyerScraper`, `IListingParser`, `IProfileParser`) zgodnie z zasadą odwrócenia zależności, co ułatwia testowanie i rozwój.
*   Projekt wykorzystuje **uv** – nowoczesny i szybki menedżer pakietów dla Pythona.

## Instalacja

Do zarządzania projektem wykorzystywane jest narzędzie `uv`.

1.  **Sklonuj repozytorium:**
    ```bash
    git clone <adres-repozytorium>
    cd "AsyncLawyerScrapper"
    ```

2.  **Zainstaluj uv (jeśli nie posiadasz):**
    ```bash
    pip install uv
    ```

3.  **Zainstaluj zależności i środowisko wirtualne:**
    ```bash
    uv sync
    ```
    Komenda ta utworzy wirtualne środowisko (`.venv`) i zainstaluje wszystkie biblioteki zdefiniowane w `pyproject.toml`.

## Uruchomienie

### `main.py`

Aby uruchomić aplikację, należy wydać komendę:

```bash
uv run main.py
````

### Wykorzystanie w kodzie

Aby skorzystać ze scrapera w kodzie, należy zaimportować klasę `AsyncLawyerScraper`.

Przykładowy skrypt uruchamiający:

```python
import asyncio
from projekt.src.scraper import AsyncLawyerScraper

async def main():
    # Inicjalizacja scrapera
    scraper = AsyncLawyerScraper(concurrency_limit=5)
    
    # Lista URLi stron z wynikami wyszukiwania (paginacja)
    urls = {
        "https://www.rejestradwokatow.pl/adwokat/wyszukaj/strona/1",
        "https://www.rejestradwokatow.pl/adwokat/wyszukaj/strona/2"
    }
    
    # Uruchomienie procesu pobierania
    lawyers = await scraper.scrape_urls(urls)
    
    # Wyświetlenie wyników
    for lawyer in lawyers:
        print(f"{lawyer.first_name} {lawyer.last_name} - {lawyer.status}")

if __name__ == "__main__":
    asyncio.run(main())
```

## Struktura projektu

* `/src/` - Kod źródłowy aplikacji.
    * `scraper.py` - Główna logika pobierania i parsowania.
    * `models.py` - Modele danych (dataclasses).
    * `interfaces.py` - Interfejsy abstrakcyjne.
    * `repository.py` - Implementacje repozytoriów do zapisu danych.
* `/tests/` - Testy jednostkowe i integracyjne.
* `main.py` - Punkt wejścia do aplikacji.
* `pyproject.toml` - Konfiguracja projektu i zależności.
* `README.md` - Opis projektu.
* `output` - Katalog na wyjściowe pliki CSV.
