# Felskálázó

Ingyenes, egyszerű játék-felskálázó Windowsra. A játékot kisebb felbontáson futtatod (több FPS), ez a program pedig felnagyítja és élesíti a képet teljes képernyőre.

Bármilyen videókártyával működik, régebbiekkel is (pl. AMD RX 580).

## Használat

### A legegyszerűbb: exe
1. Menj a **Releases** részhez (jobb oldalt), és töltsd le a `Felskalazo.exe`-t.
2. Indítsd el a játékot **ablakos módban**, kisebb felbontáson (pl. 1280×720).
3. Indítsd el a `Felskalazo.exe`-t. Kilépés: **F10**.

### Pythonnal
1. Telepítsd a [Pythont](https://www.python.org/downloads/) (telepítéskor pipáld be az *Add python.exe to PATH* opciót).
2. Töltsd le a projektet: zöld **Code** gomb → **Download ZIP**, majd csomagold ki.
3. Kattints duplán az `INDITAS.bat` fájlra. Első indításkor magától feltelepít mindent.
4. Írd be a játék nevét (Enter = Fortnite). Kilépés: **F10**.

## Beállítások

```
python felskalazo.py --ablak "Fortnite" --elesites 0.5
```

| Kapcsoló     | Jelentés                                   | Alapérték  |
|--------------|--------------------------------------------|------------|
| `--ablak`    | a játékablak címének egy része             | `Fortnite` |
| `--elesites` | élesítés erőssége, 0.0 (ki) – 1.0 (erős)   | `0.5`      |

## Hogyan működik?

1. Rögzíti a játékablak képét (DXGI Desktop Duplication).
2. A videókártyán felnagyítja (bikubikus szűrő), majd adaptív élesítést tesz rá.
3. Egy keret nélküli, teljes képernyős ablakban megjeleníti. Ez az ablak átengedi a kattintásokat, és ki van zárva a rögzítésből.

A játékba nem nyúl bele, nem módosít fájlokat, csak a képernyőt olvassa, ahogy a felvevőprogramok.

## Ismert korlátok

- Windows 10 (2004) vagy újabb kell.
- A játék csak ablakos módban rögzíthető.
- Menükben az egérkattintás helye nem pontosan egyezik a nagyított képpel.
- Az elsődleges monitoron működik.

## Licenc

MIT
