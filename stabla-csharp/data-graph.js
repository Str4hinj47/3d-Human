/* Mapa znanja — binarna stabla u C# (III razred, Strukture podataka)
   Izvor: "Stabla_CSharp_teorija_i_beleske_final (1).pdf" i "stabla.pdf" */
'use strict';

// Svaki čvor: id, naslov, kratki opis, pozicija na mapi, procenjeni minut, status prema broju pitanja
const GRAPH_NODES = [
  { id: 'hijerarhija', num: 1, title: 'Redosled i hijerarhija', short: 'Linearne naspram nelinearnih struktura i zašto biramo stablo.', x: 118, y: 140, tag: 'Uvod', points: ['redosled 1→2→3→4', 'hijerarhija veza = pripadnost', 'struktura biramo prema problemu'] },
  { id: 'formalna-definicija', num: 2, title: 'Formalna definicija stabla', short: 'Konačan, neprazan, povezan neusmeren graf bez ciklusa; |E| = |V| − 1.', x: 353, y: 140, tag: 'Teorija', points: ['|E| = |V| − 1 za n ≥ 1', 'tačno jedna prosta putanja', 'ukorenjeno stablo: koren bez roditelja'] },
  { id: 'cvor-grana-koren', num: 3, title: 'Čvor, grana, koren', short: 'Osnovna terminologija i brojanje: 5 čvorova ⇒ 4 grane.', x: 588, y: 140, tag: 'Terminologija', points: ['čvor = jedan element', 'grana = veza dva čvora', 'koren = početni čvor'] },
  { id: 'veze-roditelj-deca', num: 4, title: 'Roditelj, deca, brat, predak', short: 'Odnosi u stablu: roditelj, deca, braća, predak i potomak.', x: 823, y: 140, tag: 'Terminologija', points: ['roditelj = 9 za čvor 7', 'deca čvora 9 su 4 i 7', '2 je brat čvora 9', '5 je predak čvora 7'] },
  { id: 'list-podstablo', num: 5, title: 'List, podstablo, unutrašnji čvor', short: 'Čvor i svi njegovi potomci čine podstablo; list nema dece.', x: 1058, y: 140, tag: 'Terminologija', points: ['listovi: 4, 7, 2', 'podstablo čvora 9 = {9, 4, 7}', 'unutrašnji čvorovi: 5 i 9'] },
  { id: 'dubina-visina', num: 6, title: 'Dubina i visina', short: 'Dubina = broj grana od korena; visina = najveći broj grana do lista.', x: 1293, y: 140, tag: 'Merenje', points: ['nivoi broje od 0', 'čvor 2: dubina 1, visina 0', 'visina stabla = visina korena = 2'] },

  { id: 'binarno-stablo', num: 7, title: 'Binarno stablo', short: 'Svaki čvor ima najviše dvoje dece; razlikujemo levo i desno.', x: 1293, y: 395, tag: 'Vrsta stabla', points: ['najviše dvoje dece', 'bez dece / levo / desno / oba', 'levo i desno dete su različiti položaji'] },
  { id: 'null-mesto', num: 8, title: 'null znači „nema deteta“', short: 'null veza = dete ne postoji; čvor sa vrednošću 0 ipak postoji.', x: 1058, y: 395, tag: 'Reference', points: ['null ≠ čvor sa 0', 'Levo i Desno mogu biti null', 'bez provere sledi NullReferenceException'] },
  { id: 'cvor-klasa', num: 9, title: 'Klasa Cvor u C#', short: 'Čvor kao objekat: polja Vrednost, Levo, Desno i konstruktor.', x: 823, y: 395, tag: 'C# kod', points: ['public int Vrednost', 'public Cvor? Levo / Desno', 'konstruktor postavlja Levo/Desno na null'] },
  { id: 'new-referenca', num: 10, title: 'new i reference', short: 'new pravi objekat; promenljiva čuva referencu na njega.', x: 588, y: 395, tag: 'C# kod', points: ['jedan objekat u memoriji', 'promenljiva = referenca', 'novi čvor još nema dece'] },
  { id: 'sastavljanje', num: 11, title: 'Sastavljanje stabla', short: 'Prvo koren, pa deca; dete povezujemo tek kada roditelj postoji.', x: 353, y: 395, tag: 'C# kod', points: ['koren ← NOVI_ČVOR(5)', 'veze prate crtež 5 / 9 2 / 4 7', '5 čvorova, 4 grane'] },
  { id: 'putanja', num: 12, title: 'Čitanje putanje kroz objekat', short: 'koren.Levo.Desno.Vrednost = 7 — veza po veza do podatka.', x: 118, y: 395, tag: 'C# kod', points: ['leva veza → 9', 'desna veza → 7', 'Vrednost → 7'] },

  { id: 'rekurzija', num: 13, title: 'Rekurzija na podstablu', short: 'Isti problem na manjoj strukturi; bazni slučaj je prazno podstablo.', x: 118, y: 650, tag: 'Algoritam', points: ['provera: postoji li čvor', 'pozivi za levu i desnu granu', 'vraćanje rezultata: 1 + 3 + 1 = 5'] },
  { id: 'broj-cvorova', num: 14, title: 'Zadatak: BrojCvorova', short: 'Broj svih čvorova u podstablu — prvi pravi rekurzivni suma.', x: 353, y: 650, tag: 'Zadatak', points: ['prazno → 0', '1 + broj(levo) + broj(desno)', 'za celo stablo: 5'] },
  { id: 'zbir', num: 15, title: 'Zadatak: Zbir vrednosti', short: 'Brojač pretvaramo u zbir: umesto 1 sabiramo Vrednost.', x: 588, y: 650, tag: 'Zadatak', points: ['prazno → 0', 'vrednost + zbir(levo) + zbir(desno)', 'za celo stablo: 27'] },
  { id: 'broj-listova', num: 16, title: 'Zadatak: BrojListova', short: 'List = čvor kome oba deteta nedostaju (Levo == null && Desno == null).', x: 823, y: 650, tag: 'Zadatak', points: ['prazno → 0', 'oba deteta null → 1', 'za celo stablo: 3'] },
  { id: 'stablo-pretrage', num: 17, title: 'Uvod u stablo pretrage', short: 'Posebna vrsta sa dodatnim pravilom o poretku vrednosti.', x: 1058, y: 650, tag: 'Dalje teme', points: ['obično binarno = bilo koji poredak', 'stablo pretrage = pravilo poretka', 'služi bržoj pretrazi kolekcije'] },
  { id: 'primena', num: 18, title: 'Primene i algoritamski značaj', short: 'Direktorijumi, trie, indeksi baza, mrežno rutiranje; visina određuje brzinu.', x: 1293, y: 650, tag: 'Dalje teme', points: ['hijerarhija = pripadnost (direktorijumi)', 'trie = reči po zajedničkim počecima', 'brzina zavisi od visine stabla'] },
];

const GRAPH_EDGES = [
  ['hijerarhija', 'formalna-definicija'],
  ['formalna-definicija', 'cvor-grana-koren'],
  ['cvor-grana-koren', 'veze-roditelj-deca'],
  ['veze-roditelj-deca', 'list-podstablo'],
  ['list-podstablo', 'dubina-visina'],
  ['cvor-grana-koren', 'binarno-stablo'],
  ['binarno-stablo', 'null-mesto'],
  ['null-mesto', 'cvor-klasa'],
  ['cvor-klasa', 'new-referenca'],
  ['new-referenca', 'sastavljanje'],
  ['sastavljanje', 'putanja'],
  ['putanja', 'rekurzija'],
  ['list-podstablo', 'rekurzija'],
  ['rekurzija', 'broj-cvorova'],
  ['broj-cvorova', 'zbir'],
  ['rekurzija', 'broj-listova'],
  ['binarno-stablo', 'stablo-pretrage'],
  ['stablo-pretrage', 'primena'],
];

const GRAPH_NODE_INDEX = Object.fromEntries(GRAPH_NODES.map(n => [n.id, n]));
const PREREQS = {};
const FOLLOWS = {};
for (const [a, b] of GRAPH_EDGES) {
  (PREREQS[b] = PREREQS[b] || []).push(a);
  (FOLLOWS[a] = FOLLOWS[a] || []).push(b);
}
