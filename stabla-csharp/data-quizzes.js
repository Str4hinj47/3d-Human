/* Kvizovi — binarna stabla u C#. answer je indeks tačne opcije. */
'use strict';

const QUIZZES = {
  'hijerarhija': { title: 'Redosled i hijerarhija', questions: [
    { q: 'Čime se veze u stablu razlikuju od veza u nizu?', options: ['Pokazuju poziciju, ne pripadnost', 'Pokazuju pripadnost, ne redosled', 'Pokazuju cenu operacije', 'Ničime, ista je stvar'], answer: 1, explain: 'Kod hijerarhije veza pokazuje pripadnost (roditelj–dete), a ne sledbeni redosled kao u nizu.' },
    { q: 'Koja struktura je primer hijerarhijske organizacije?', options: ['Niz celih brojeva', 'Spregnuta lista', 'Datotečni sistem (direktorijum → fajlovi)', 'Red (queue)'], answer: 2, explain: 'Direktorijum i njegovi fajlovi granaju se — to je hijerarhija; ostalo su linearne strukture.' },
    { q: 'Od čega ZAVISI izbor strukture podataka?', options: ['Samo od broja elemenata', 'Od prirode podataka, najčešćih operacija, cene, memorije i jednostavnosti', 'Samo od brzine procesora', 'Samo od jezika u kom programiramo'], answer: 1, explain: 'Stablo biramo kada hijerarhijska organizacija odgovara prirodi problema i operacijama koje najčešće izvršavamo.' },
    { q: 'U memoriji se stablo prvenstveno predstavlja kao:', options: ['Povezani objekti i reference', 'Jedna velika promenljiva tipa int', 'Jedna promenljiva tipa int', 'Nije moguće — stabla ne postoje u memoriji'], answer: 0, explain: 'Na ovom času koristimo objekte i reference; u određenim slučajevima i niz može da predstavi stablo.' },
  ]},
  'formalna-definicija': { title: 'Formalna definicija stabla', questions: [
    { q: 'Formalna definicija stabla: stablo je …', options: ['povezani usmereni graf sa ciklusima', 'konačan, neprazan, povezan neusmeren graf bez ciklusa', 'bilo koji skup čvorova', 'linearna struktura sa grananjem'], answer: 1, explain: 'Upravo ta rečenica: konačan, neprazan, povezan neusmeren graf bez ciklusa.' },
    { q: 'U stablu sa n ≥ 1 čvorova, broj grana je:', options: ['n', 'n + 1', 'n − 1', '2n'], answer: 2, explain: '|E| = |V| − 1 — na primer 5 čvorova ⇒ 4 grane.' },
    { q: 'Između svaka dva čvora stabla postoji tačno jedna …', options: ['kružna putanja', 'prosta putanja', 'grana', 'preči prolaz kroz koren'], answer: 1, explain: 'Prosta putanja — čvor se ne ponavlja; jedinstvena je jer nema ciklusa i graf je povezan.' },
    { q: 'U ukorenjenom stablu, svaki čvor osim korena ima tačno:', options: ['jednog roditelja', 'dvoje dece', 'jednog potomaka', 'po jedan nivoni sused'], answer: 0, explain: 'Koren nema roditelja; svaki drugi čvor ima tačno jednog roditelja.' },
  ]},
  'cvor-grana-koren': { title: 'Čvor, grana, koren', questions: [
    { q: 'Primer stabla ima 5 čvorova. Koliko ima grana?', options: ['5', '4', '6', '3'], answer: 1, explain: '|E| = |V| − 1 = 4.' },
    { q: 'Čvor je:', options: ['veza dva čvora', 'početni čvor', 'jedan element strukture', 'putanja od korena'], answer: 2, explain: 'Čvor = jedan element; grana je veza; koren je početni čvor.' },
    { q: 'Koren je čvor koji:', options: ['ima najviše potomaka', 'nema roditelja', 'ima najmanju vrednost', 'je uvek list'], answer: 1, explain: 'Koren je početni čvor i po definiciji nema roditelja.' },
    { q: '„Svi čvorovi stabla su međusobno povezani i nema kruženja.“ Ovo je:', options: ['tačno', 'netačno — može biti kruženja', 'tačno samo za binarna stabla', 'tačno samo za koren'], answer: 0, explain: 'Povezanost i odsustvo ciklusa su delovi formalne definicije.' },
  ]},
  'veze-roditelj-deca': { title: 'Roditelj, deca, brat, predak', questions: [
    { q: 'Ko je roditelj čvora 7 u primeru 5 / 9 2 / 4 7?', options: ['5', '2', '9', '4'], answer: 2, explain: '7 je dete čvora 9.' },
    { q: 'Koja su deca čvora 9?', options: ['5 i 2', '4 i 7', '4, 7 i 2', 'samo 7'], answer: 1, explain: 'Čvor 9 ima dvoje dece: 4 (levo) i 7 (desno).' },
    { q: 'Čvor 2 je u odnosu na čvor 9:', options: ['roditelj', 'potomak', 'brat', 'predak'], answer: 2, explain: 'Isti roditelj (5) ⇒ 2 i 9 su braća.' },
    { q: 'Čvor 5 je u odnosu na čvor 7:', options: ['roditelj', 'predak', 'brat', 'list'], answer: 1, explain: '5 → 9 → 7: 5 je na putanji od korena do 7, dakle predak (i deda).' },
  ]},
  'list-podstablo': { title: 'List, podstablo, unutrašnji čvor', questions: [
    { q: 'Koji čvorovi su listovi u primeru stabla?', options: ['5 i 9', '9 i 2', '4, 7 i 2', 'samo 4 i 7'], answer: 2, explain: 'List nema nijedno dete: 4, 7 i 2.' },
    { q: 'Podstablo čvora 9 sadrži:', options: ['samo 9', '9, 4 i 7', 'sve čvorove', '5, 9, 4'], answer: 1, explain: 'Podstablo = čvor i svi njegovi potomci: 9, 4, 7.' },
    { q: 'Unutrašnji čvorovi ovog stabla su:', options: ['4, 7, 2', '5 i 9', 'samo 5', '9 i 2'], answer: 1, explain: 'Unutrašnji = imaju bar jedno dete: 5 i 9.' },
    { q: 'List se u C# uslovu prepoznaje kao:', options: ['cvor == null', 'cvor.Levo == null || cvor.Desno == null', 'cvor.Levo == null && cvor.Desno == null', 'cvor.Vrednost == 0'], answer: 2, explain: 'List nema NIJEDNO dete, pa oba polja moraju biti null.' },
  ]},
  'dubina-visina': { title: 'Dubina i visina', questions: [
    { q: 'Dubina čvora je:', options: ['broj potomka', 'broj grana od korena do tog čvora', 'broj grana od čvora do lista', 'broj čvora po vrednosti'], answer: 1, explain: 'Dubina se meri od korena naniže, u granama.' },
    { q: 'Nivo korena je:', options: ['1', '0', 'dubina stabla', 'visina stabla'], answer: 1, explain: 'Nivoi se broje od 0: koren je nivo 0.' },
    { q: 'Dubina čvora 2 u primeru stabla je:', options: ['0', '2', '1', '3'], answer: 2, explain: 'Grana 5 → 2, jedna grana od korena.' },
    { q: 'Visina stabla (u granama) u primeru iznosi:', options: ['3', '1', '0', '2'], answer: 3, explain: 'Visina stabla = visina korena = 2 grane (nivoi 0, 1, 2).' },
    { q: 'Čvor 2 je list. Njegova visina je:', options: ['0', '1', '2', 'jednaka dubini'], answer: 0, explain: 'Od lista do nekog njegovog lista je 0 grana.' },
  ]},
  'binarno-stablo': { title: 'Binarno stablo', questions: [
    { q: 'Svaki čvor binarnog stabla ima najviše:', options: ['jednog deteta', 'dvoje dece', 'troje dece', 'koliko hoće'], answer: 1, explain: 'Najviše dvoje dece: levo i desno.' },
    { q: 'Koji slučajevi su mogući za jedan čvor binarnog stabla?', options: ['Samo 0 ili 2 dece', 'Bez dece, samo levo, samo desno, oba — sva četiri', 'Najmanje jedno dete', 'Uvek tačno dvoje dece'], answer: 1, explain: '0, 1 (levo ili desno) ili 2 — četiri slučaja.' },
    { q: 'Da li se levo i desno dete razlikuju?', options: ['Ne, poredak je nebitan', 'Da — to su dva različita položaja', 'Da, ali samo po tipu podatka', 'Ne, u binarnom stablu su isti'], answer: 1, explain: 'Levo i desno su različiti slotovi; stablo 5(9 levo) nije isto kao 5(9 desno).' },
    { q: 'U običnom binarnom stablu vrednosti mogu biti:', options: ['samo rastućim poretkom', 'samo opadajućim', 'u bilo kom poretku', 'samo parni brojevi'], answer: 2, explain: 'Poredak uvodi tek stablo pretrage — dodatno pravilo o poretku.' },
  ]},
  'null-mesto': { title: 'null znači „dete ne postoji“', questions: [
    { q: 'Šta znači null u polju cvor.Desno?', options: ['Desno dete ima vrednost 0', 'Desno dete ne postoji', 'Desno dete ima vrednost null, što je 0', 'Došlo je do greške'], answer: 1, explain: 'null je odsustvo reference — dete jednostavno ne postoji.' },
    { q: 'Čvor sa vrednošću 0:', options: ['ne postoji', 'postoji — 0 je vrednost, kao i svaka druga', 'postoji, ali se tretira kao null', 'nije dozvoljen u binarnom stablu'], answer: 1, explain: 'Vrednost 0 nije isto što i null; čvor sa 0 je potpuno validan čvor.' },
    { q: 'Pristupanje cvor.Desno.Vrednost kada je cvor.Desno == null:', options: ['vrati 0', 'vrati null', 'baca NullReferenceException', 'zaustavlja program bez greške'], answer: 2, explain: 'Dereferenciranje null reference u C# baca NullReferenceException — zato prvo provera.' },
    { q: 'Deklaracija Cvor? Levo; — upitnik znači:', options: ['Levo je obavezno polje', 'referenca sme biti null', 'Levo čuva vrednost tipa cvor?', 'radi se o pokazivaču na bazni tip'], answer: 1, explain: 'Upitnik označava nullable referencu — može pokazivati na objekat ili u prazno.' },
  ]},
  'cvor-klasa': { title: 'Klasa Cvor u C#', questions: [
    { q: 'Koja polja ima klasa Cvor?', options: ['Podatak, Sledeci, Prethodni', 'Vrednost, Levo, Desno', 'Vrednost, Roditelj', 'Kljuc, Deca[]'], answer: 1, explain: 'Podatak (Vrednost) i dve veze ka deci (Levo, Desno).' },
    { q: 'Šta konstruktor Cvor(int vrednost) radi?', options: ['Pravi na oba deteta', 'Postavlja Vrednost, a Levo i Desno na null', 'Briše staru vrednost', 'Zahteva postojeće roditelje'], answer: 1, explain: 'Novi čvor: Vrednost postavljena, Levo i Desno prazne reference.' },
    { q: 'class Cvor je u suštini:', options: ['jedno konkretno stablo', 'šablon (opis) jednog čvora', 'niz čvorova', 'izvršna naredba'], answer: 1, explain: 'Klasa opisuje jedan čvor; stablo nastaje povezivanjem objekata dodelama.' },
    { q: 'Red 4–5 (public Cvor? Levo; public Cvor? Desno;) — šta opisuju?', options: ['Podatak u čvoru', 'Veze ka deci', 'Konstruktor', 'Metode za ispis'], answer: 1, explain: 'Levo i Desno su veze ka levom i desnom detetu; ? znači da smeju biti null.' },
  ]},
  'new-referenca': { title: 'new i reference', questions: [
    { q: 'Šta radi izraz new Cvor(5)?', options: ['Kreira promenljivu tipa int', 'Pravi novi objekat u memoriji', 'Briše postojeći čvor', 'Vraća referencu na koren'], answer: 1, explain: 'new uvek pravi objekat; promenljiva čuva referencu na njega.' },
    { q: 'Posle naredbe Cvor koren = new Cvor(5); šta vrijedi?', options: ['koren.Levo i koren.Desno su null', 'koren.Levo pokazuje na 5', 'koren je vrednost 5', 'koren još ne postoji'], answer: 0, explain: 'Konstruktor ostavlja oba deteta na null — novi čvor još nema dece.' },
    { q: 'koren.Levo = new Cvor(9); — u koren.Levo se čuva:', options: ['kopija objekta 9', 'referenca (adresa) na novi objekat', 'vrednost 9', 'null'], answer: 1, explain: 'Dodela čuva vezu do objekta — ne pravi kopiju objekta.' },
    { q: 'Posle oba dodeljivanja (koren.Levo = …, koren.Desno = …), izraz koren.Levo.Vrednost je:', options: ['5', '2', '9', 'greška'], answer: 2, explain: 'koren.Levo pokazuje na čvor 9, pa je Vrednost 9.' },
  ]},
  'sastavljanje': { title: 'Sastavljanje stabla', questions: [
    { q: 'Ispravan redosled gradnje stabla je:', options: ['prvo deca, pa koren', 'prvo koren, pa povezujemo decu', 'bilo koji — nema veze', 'prvo listovi, pa sredina'], answer: 1, explain: 'Dete povezujemo tek kada roditelj postoji — počinjemo od korena.' },
    { q: 'Posle svih pet linija iz zadatka 1, vrednost koren.Levo.Desno.Vrednost je:', options: ['9', '4', '7', '5'], answer: 2, explain: 'koren → 5, Levo → 9, Desno → 7.' },
    { q: 'Koliko puta se u rešenju zadatka 1 poziva new Cvor?', options: ['3', '4', '5', '7'], answer: 2, explain: 'Po jedan za 5, 9, 2, 4 i 7 — ukupno 5 objekata.' },
    { q: 'Redosled ispisa vrednosti u rešenju zadatka 1:', options: ['Console.WriteLine(koren.Levo.Desno.Vrednost); // 7', 'Console.WriteLine(koren.Desno.Vrednost); // 2', 'Console.WriteLine(koren.Vrednost); // 5', 'Console.WriteLine(7);'], answer: 0, explain: 'Zadatak traži desno dete čvora 9 — to je 7.' },
  ]},
  'putanja': { title: 'Čitanje putanje kroz objekat', questions: [
    { q: 'Izraz koren.Levo.Desno.Vrednost čita se:', options: ['sleva nadesno, veza po veza', 'zdesna nalevo', 'randomno', 'od liša naviše'], answer: 0, explain: 'koren → Levo (9) → Desno (7) → Vrednost (7).' },
    { q: 'Ako je koren.Levo == null, pristup koren.Levo.Desno:', options: ['vrati null', 'baca NullReferenceException', 'vrati 0', 'napravi novi čvor'], answer: 1, explain: 'Dereferenciranje null baca izuzetak — zato je provera obavezna.' },
    { q: 'Kojim redosledom prolazimo čvorove na putanji do čvora 7?', options: ['5 → 2 → 7', '5 → 9 → 7', '9 → 5 → 7', '7 → 9 → 5'], answer: 1, explain: 'Koren 5, levo na 9, desno na 7.' },
    { q: '„Do traženog čvora stižemo uvek od korena.“ Ovo je:', options: ['netačno — postoji direktan pristup', 'tačno — samo kroz veze od korena', 'tačno samo za korene', 'nebitno za male stabla'], answer: 1, explain: 'Nema direktnog pristupa: svaki čvor dostižemo prateći veze od korena.' },
  ]},
  'rekurzija': { title: 'Rekurzija na podstablu', questions: [
    { q: 'Zašto je rekurzija prirodan alat za stabla?', options: ['Zato što je brža od petlje', 'Zato što je podstablo manje stablo istog oblika', 'Zato što ne koristi memoriju', 'Zato što ne zahteva uslov zaustavljanja'], answer: 1, explain: 'Isti problem na manjoj strukturi — to je definicija rekurzije na stablu.' },
    { q: 'Bazni slučaj (uslov zaustavljanja) kod rekurzije nad stablom:', options: ['cvor.Vrednost == 0', 'cvor == null', 'cvor je list', 'cvor.Levo == cvor.Desno'], answer: 1, explain: 'Prazno podstablo — do njega dolazimo preko dece.' },
    { q: 'Ispravan redosled koraka:', options: ['pozivi → provera → vraćanje', 'vraćanje → provera → pozivi', 'provera → pozivi → vraćanje', 'redosled nije bitan'], answer: 2, explain: 'Prvo provera (postoji li čvor), pa pozivi za decu, pa vraćanje kombinovanog rezultata.' },
    { q: 'Za celo stablo, rekurzivno računanje BrojCvorova: koren dobija sabirake …', options: ['1 + 1 + 1 = 3', '1 + 3 + 1 = 5', '2 + 2 + 1 = 5', '0 + 5 + 0 = 5'], answer: 1, explain: 'Levo podstablo broji 3 (9, 4, 7), desno 1 (2), plus sam koren: 5.' },
    { q: 'Preskočen bazni slučaj dovodi do:', options: ['pogrešnog rezultata 1', 'beskonačne rekurzije i pucanja steka', 'tačno odgovora, samo sporije', 'kompilacione greške'], answer: 1, explain: 'Bez null-provere pozivi se nikad ne zaustavljaju — StackOverflowException.' },
  ]},
  'broj-cvorova': { title: 'Zadatak: BrojCvorova', questions: [
    { q: 'BrojCvorova(null) vraća:', options: ['1', '0', '-1', 'Grešku'], answer: 1, explain: 'Prazno podstablo ima 0 čvorova — to je bazni slučaj.' },
    { q: 'BrojCvorova(koren) za primer stabla vraća:', options: ['4', '5', '7', '3'], answer: 1, explain: '1 + 3 + 1 = 5.' },
    { q: 'Zašto je parametar Cvor? cvor, a ne Cvor cvor?', options: ['Zbog brzine', 'Zato što null podstablo mora biti prosleđeno', 'Zbog ispisivanja', 'Cvor? se bolje uklapa u int'], answer: 1, explain: 'Listovi prosleđuju null na decu — bazni slučaj zahteva nullable tip.' },
    { q: 'Koliko puta se poseti svaki čvor pri računanju?', options: ['onoliko puta kolika je visina', 'dva puta', 'tačno jednom', 'beskonačno'], answer: 2, explain: 'Svaki čvor se poseti tačno jednom — složeno O(n).' },
  ]},
  'zbir': { title: 'Zadatak: Zbir vrednosti', questions: [
    { q: 'Zbir(null) vraća:', options: ['0', '1', 'null', '-1'], answer: 0, explain: 'Prazno podstablo doprinosi zbirom 0.' },
    { q: 'Zbir(koren) za primer stabla (5,9,2,4,7) iznosi:', options: ['18', '22', '27', '34'], answer: 2, explain: '5 + 20 + 2 = 27.' },
    { q: 'U odnosu na BrojCvorova, jedina razlika je:', options: ['umesto 1 sabiramo cvor.Vrednost', 'druga imena promenljivih', 'druga provera null', 'nijedna — isti je zbir'], answer: 0, explain: 'Kostur rekurzije ostaje isti; menja se samo sabirak.' },
    { q: 'Zbir za jednočlano stablo vrednosti 8 je:', options: ['0', '1', '8', '9'], answer: 2, explain: '8 + 0 + 0 = 8.' },
  ]},
  'broj-listova': { title: 'Zadatak: BrojListova', questions: [
    { q: 'BrojListova(null) vraća:', options: ['0', '1', '-1', 'grešku'], answer: 0, explain: 'Prazno podstablo nema listova.' },
    { q: 'Uslov da je čvor list:', options: ['cvor.Levo == null || cvor.Desno == null', 'cvor.Levo == null && cvor.Desno == null', 'cvor == null', 'cvor.Vrednost == 0'], answer: 1, explain: 'OBA deteta moraju da nedostaju.' },
    { q: 'BrojListova(koren) za primer stabla vraća:', options: ['2', '3', '4', '5'], answer: 1, explain: 'Listovi: 4, 7, 2 — ukupno 3.' },
    { q: 'Stablo sa jednim jedinim čvorom ima:', options: ['0 listova', '1 list', '2 lista', 'koliko i grana'], answer: 1, explain: 'Taj čvor nema dece, dakle sam je list.' },
  ]},
  'stablo-pretrage': { title: 'Uvod u stablo pretrage', questions: [
    { q: 'Šta razlikuje stablo pretrage od običnog binarnog stabla?', options: ['Broj dece po čvoru', 'Dodatno pravilo o poretku vrednosti', 'Tip podatka koji čuva', 'To što nema koren'], answer: 1, explain: 'Stablo pretrage uvodi pravilo poretka: levo manje, desno veće.' },
    { q: '„Stablo pretrage služi organizaciji kolekcije radi pretrage, dodavanja i brisanja.“ Ovo je:', options: ['tačno', 'netačno', 'tačno samo za trijejeve', 'tačno samo za nizove'], answer: 0, explain: 'Upravo njegova primena — kolekcije sa sistematskom pretragom.' },
    { q: 'Trie organizuje reči prema:', options: ['dužini reči', 'abecednom redosledu bez strukture', 'zajedničkim počecima', 'učestalosti'], answer: 2, explain: 'Trie deli reči po zajedničkim prefiksima — osnova provere pravopisa.' },
    { q: 'Klasa Cvor i rekurzivni kod se za stablo pretrage:', options: ['u potpunosti menjaju', 'ostaju isti — menja se samo pravilo ubacivanja', 'brišu jer binarna stabla više nisu potrebna', 'pretvaraju u niz'], answer: 1, explain: 'Struktura čvora i rekurzija ostaju; dodatno je pravilo o poretku pri umetanje.' },
  ]},
  'primena': { title: 'Primene i algoritamski značaj', questions: [
    { q: 'Koja hijerarhijska primena NIJE navedena u teoriji?', options: ['Directory i fajlovi', 'Struktura dokumenta', 'Raspored u meniju', 'Istorija pretraživača kao red'], answer: 3, explain: 'Istorija kao red je linearna struktura; ostalo su klasični primeri hijerarhije.' },
    { q: 'Stabla se koriste u proveri pravopisa, indeksima baza i mrežnom rutiranju. Kako?', options: ['Kao trie / stablo pretrage — organizuju pretragu', 'Kao niz indeksa', 'Kao slika za prikaz', 'Ne koriste se tamo'], answer: 0, explain: 'Trie za pravopis, indeksi baza = stabla, rutiranje koristi stabla kao hijerarhijsku mapu.' },
    { q: 'Od čega ZAVISI brzina operacija nad stablom?', options: ['Samo od broja elemenata', 'Od organizacije i VISINE stabla', 'Od boje čvorova', 'Samo od tipa podatka'], answer: 1, explain: 'Organizacija i visina su ključne — ne samo ukupan broj elemenata.' },
    { q: 'Rekurzivna ideja „podstablo kao manji primer istog problema“ važi:', options: ['samo za brojanje čvorova', 'za gotovo sve algoritme nad stablima', 'samo za binarna stabla', 'ni za šta — to je teorija radi teorije'], answer: 1, explain: 'To je osnova obilazaka, pretrage i transformacija stabala.' },
  ]},
};

const PASS_RATIO = 0.7;

const FINAL_EXAM = { title: 'Završni ispit — Stabla u C#', passRatio: 0.7, questions: [
  { q: 'U stablu sa n = 6 čvorova, broj grana je:', options: ['6', '5', '7', '4'], answer: 1, explain: '|E| = |V| − 1 = 5.' },
  { q: 'Dubina čvora 7 u primeru stabla je:', options: ['1', '2', '0', '3'], answer: 1, explain: '5 → 9 → 7: dve grane.' },
  { q: 'Visina čvora 9 u primeru stabla je:', options: ['0', '2', '1', '3'], answer: 2, explain: '9 → 4 (ili 7) je jedna grana do lista.' },
  { q: 'Koji čvorovi su listovi?', options: ['5, 9', '4, 7, 2', '9, 2', '5, 4, 7'], answer: 1, explain: 'List nema nijedno dete: 4, 7, 2.' },
  { q: 'koren.Levo.Desno.Vrednost iznosi:', options: ['9', '4', '7', '2'], answer: 2, explain: 'koren → 5, Levo → 9, Desno → 7, Vrednost → 7.' },
  { q: 'BrojCvorova(koren) vraća:', options: ['4', '5', '6', '3'], answer: 1, explain: '1 + 3 + 1 = 5.' },
  { q: 'Zbir(koren) vraća:', options: ['18', '22', '27', '34'], answer: 2, explain: '5 + 9 + 2 + 4 + 7 = 27.' },
  { q: 'BrojListova(koren) vraća:', options: ['2', '3', '4', '1'], answer: 1, explain: 'Listovi: 4, 7, 2.' },
  { q: 'Bazni slučaj rekurzije nad stablom:', options: ['cvor.Vrednost == 0', 'cvor == null', 'cvor.Levo == cvor.Desno', 'cvor je list'], answer: 1, explain: 'Prazno podstablo zaustavlja rekurziju.' },
  { q: 'Stablo pretrage se od običnog binarnog stabla razlikuje:', options: ['brojem dece', 'tip podatka', 'pravilom o poretku vrednosti', 'time što je manje'], answer: 2, explain: 'Uvodi pravilo poretka: levo podstablo manje, desno veće.' },
]};
