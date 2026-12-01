/* Mapa znanja — Algoritmi i strukture podataka
   Izvor: rukom pisane beleške (grafovi, stek/red/deque, Master teorem, analiza petlji) */
'use strict';

const GRAPH_NODES = [
  { id: 'analiza-petlji', num: 1, title: 'Analiza petlji', short: 'Brojanje koraka petlje: sukcesivna sabiranja, Σ, Θ-notacija.', x: 118, y: 140, tag: 'Složenost', points: ['T(n) za for i := 1 to n je Θ(n)', 'ugnježdena petlja: Σ i = n(n+1)/2', 'petlja sa k *= 2: Θ(log n)'] },
  { id: 'rast-funkcija', num: 2, title: 'Poređenje rasta funkcija', short: 'log n ≺ n ≺ n log n ≺ n² ≺ 2^n ≺ n! — asinptotska hijerarhija.', x: 510, y: 140, tag: 'Složenost', points: ['log n ≺ n ≺ n log n', 'polinom ≺ eksponencijalno ≺ n!', 'O / Ω / Θ oznake'] },
  { id: 'master-teorem', num: 3, title: 'Master teorem (teorija)', short: 'T(n) = a·T(n/b) + f(n) — tri slučaja i uslov regularnosti.', x: 902, y: 140, tag: 'Rekurzije', points: ['a ≥ 1, b > 1', 'slučaj 1: f = O(n^(log_b a − ε))', 'slučaj 2: f = Θ(n^log_b a)', 'slučaj 3: f = Ω(n^(log_b a + ε)) + regularnost'] },
  { id: 'master-primeri', num: 4, title: 'Master teorem (primeri)', short: '9T(n/3)+n → Θ(n²); 8T(n/2)+n² → Θ(n³); 2T(n/2)+n → Θ(n log n).', x: 1294, y: 140, tag: 'Rekurzije', points: ['9T(n/3) + n → Θ(n²)', '8T(n/2) + n² → Θ(n³)', 'T(n) = T(2n) + 1 → Θ(log n)', 'Fibonacci: Θ(φ^n)'] },
  { id: 'stablo-poziva', num: 5, title: 'Dokaz: stablo poziva', short: 'Rekurzija kao stablo poziva — nivo i ima a^i čvorova; zbir po nivoima.', x: 1294, y: 395, tag: 'Dokazi', points: ['nivo i: a^i čvorova veličine n/b^i', 'visina stabla = log_b n', 'indukcija: baza + korak'] },
  { id: 'stek', num: 6, title: 'Stek (LIFO)', short: 'Last in, first out; push/pop/top — sve O(1).', x: 902, y: 395, tag: 'Strukture', points: ['LIFO', 'push/pop/peek u O(1)', 'funkcijski pozivi, undo'] },
  { id: 'red', num: 7, title: 'Red (FIFO)', short: 'First in, first out; enqueue/dequeue u O(1) uz kružni bafer.', x: 510, y: 395, tag: 'Strukture', points: ['FIFO', 'enqueue/dequeue u O(1)', 'raspoređivanje, BFS'] },
  { id: 'deque', num: 8, title: 'Deque — dvostruki red', short: 'Umetanje/brisanje na oba kraja u O(1); osnova BFS optimizacija.', x: 118, y: 395, tag: 'Strukture', points: ['double-ended queue', 'operacije na oba kraja', 'sliding window, BFS'] },
  { id: 'max-stack', num: 9, title: 'Zadatak: MaxStack i niz', short: 'push/pop/getMax u O(1); obrada niza [5,58,12,4,2,13,18,1,8].', x: 118, y: 650, tag: 'Zadatak', points: ['getMax u O(1)', 'čuva istoriju maksimuma', 'čitanje brojeva sa ulaza'] },
  { id: 'zagrade', num: 10, title: 'Zadatak: uravnotežene zagrade', short: 'Stek za otvorene zagrade; inverse() uparuje parove; O(n).', x: 510, y: 650, tag: 'Zadatak', points: ['( ) [ ] { }', 'inverse(c): otvorena → zatvorena', 'stek mora biti prazan na kraju'] },
  { id: 'grafovi', num: 11, title: 'Grafovi — reprezentacije', short: 'G = (V,E); matrica susedstva vs lista susedstva; |E| = n(n−1)/2.', x: 902, y: 650, tag: 'Grafovi', points: ['matrica: O(n²) memorije', 'lista: O(n + m) memorije', 'zbir stepena = 2|E|'] },
  { id: 'usmereni-graf', num: 12, title: 'Zadatak: usmereni graf', short: 'E = {(1,2),(1,3),(2,3),(3,4),(4,2),(4,5),(5,5)} — matrica, lista, ciklus 2→3→4→2.', x: 1294, y: 650, tag: 'Grafovi', points: ['smer grane je bitan', 'ulazni/izlazni stepen', 'ciklus 2→3→4→2'] },
];

const GRAPH_EDGES = [
  ['analiza-petlji', 'rast-funkcija'],
  ['rast-funkcija', 'master-teorem'],
  ['master-teorem', 'master-primeri'],
  ['master-primeri', 'stablo-poziva'],
  ['stek', 'red'],
  ['red', 'deque'],
  ['stek', 'max-stack'],
  ['stek', 'zagrade'],
  ['grafovi', 'usmereni-graf'],
];

const GRAPH_NODE_INDEX = Object.fromEntries(GRAPH_NODES.map(n => [n.id, n]));
const PREREQS = {};
const FOLLOWS = {};
for (const [a, b] of GRAPH_EDGES) {
  (PREREQS[b] = PREREQS[b] || []).push(a);
  (FOLLOWS[a] = FOLLOWS[a] || []).push(b);
}
