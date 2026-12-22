# Zasady dla tego projektu

## Galeria (`/galeria`): ustalone z właścicielem, nie zmieniać bez pytania

Oglądana głównie na telewizorze i projektorze, często z pilotem albo nieruchomym kursorem.

- **Strzałki po bokach stoją na tej samej wysokości na każdym slajdzie**, w każdym albumie. Nie mogą zależeć od paska, zdjęcia
  ani rodzaju slajdu. Pilnuje tego `test_the_arrows_stay_at_one_height`.
- Zdjęcie jest najważniejsze: jedno na ekran, prawie na całą wysokość, nigdy nie przycięte.
- Za zdjęciem zostaje kolor i motyw prezentacji, lekko przygaszony. Nie czarne ani puste tło.
- Pasek z trasą i samochodem (papugą) jest na mapach, tekstach i animacjach, a przy zdjęciach się chowa.
- Słabsze zdjęcia tylko jako dodatek obok tekstu. Zdjęcia obrobione przez właściciela mają pierwszeństwo przed oryginałami.
- Zmiany sprawdzać w obu albumach, w 1920x1080, 960x540 (Android TV) i na telefonie.

## Repozytorium

- Jest publiczne: bez zdjęć, opisów albumów (`Galeria/`, `.galeria-web/`) i zawartości `.env`.
- Push na `main` od razu wdraża stronę. Najpierw kod i wdrożenie, potem `tools/galeria.py` (zdjęcia i opisy do R2).
