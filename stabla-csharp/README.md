# Učenje — interaktivne mape znanja (Stabla u C# + Algoritmi i strukture)

Statički sajt (bez build zavisnosti) sa dve oblasti i zajedničkom početnom:

- **Početna (`index.html`)** — izbor oblasti, pretraga svih 30 lekcija, napredak po oblasti (localStorage)
- **🌳 Stabla u C# (`stabla.html`)** — binarna stabla za III razred, 18 tema:
  - **Mapa znanja** — 18 tema sa vezama preduslova, pan/zoom, lokalno praćenje statusa
  - **Lekcije** — SVG dijagrami primera stabla (5 → 9,2 → 4,7) i C# kod
  - **Kvizovi** — pitanja sa objašnjenjima + završni ispit
- **Σ Algoritmi i strukture podataka (`asd.html`)** — 12 tema: analiza petlji, rast funkcija, Master teorem, stek / red / deque, MaxStack, uravnotežene zagrade, grafovi
  - **Mapa znanja**, lekcije sa inline SVG figurama, kvizovi + završni ispit

Napredak se čuva odvojeno po oblasti (`stabla-csharp-progress-v1` i `asd-progress-v1`).

## Lokalno pokretanje

```sh
cd stabla-csharp
python3 -m http.server 8080   # pa otvori http://localhost:8080
```

## Deploy (Vercel)

Statički fajlovi, bez dependencies. Projekat: `stabla-csharp` (team `Strahinja7`).
Pozicija (rootDirectory): `stabla-csharp`; build kopira fajlove u `_site/`.
