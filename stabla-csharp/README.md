# Stabla u C# — interaktivna mapa znanja i kvizovi

Samostalni statički sajt (bez build zavisnosti) za gradivo „Stabla — Prvi čas: binarna stabla u C#“ (III razred, Strukture podataka):

- **Mapa znanja** — 18 tema sa vezama preduslova, pan/zoom, lokalno praćenje statusa (nije početo / u učenju / savladano)
- **Lekcije** — SVG dijagrami primera stabla (5 → 9,2 → 4,7) i C# kod (klasa `Cvor`, rekurzija)
- **Kvizovi** — pitanja sa objašnjenjima po temi + završni ispit; napredak u `localStorage`

## Lokalno pokretanje

```sh
cd stabla-csharp
python3 -m http.server 8080   # pa otvori http://localhost:8080
```

## Deploy (Vercel)

Statički fajlovi, bez dependencies. Projekat: `stabla-csharp` (team `Strahinja7`).
