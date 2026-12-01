/* Kvizovi — Algoritmi i strukture podataka. answer je indeks tačne opcije. */
'use strict';

const QUIZZES = {
  'analiza-petlji': {
    'title': "Analiza petlji",
    'questions': [
      {
        'q': "Kolika je složenost: for i := 1 to n do c := c + 1?",
        'options': [
          "Θ(1)",
          "Θ(n)",
          "Θ(n²)",
          "Θ(log n)"
        ],
        'answer': 1,
        'explain': "Telo se izvršava n puta, svaki put O(1)."
      },
      {
        'q': "Vrednost Σ i od i=1 do n je:",
        'options': [
          "n",
          "n²",
          "n(n+1)/2",
          "n log n"
        ],
        'answer': 2,
        'explain': "Klasična formula: n(n+1)/2."
      },
      {
        'q': "Kolika je složenost petlje k := 1; while k <= n do k := 2*k?",
        'options': [
          "Θ(n)",
          "Θ(n²)",
          "Θ(log n)",
          "Θ(√n)"
        ],
        'answer': 2,
        'explain': "k prolazi 1, 2, 4, …, n -> log₂ n koraka."
      },
      {
        'q': "Ugnježdene petlje: outer i 1..n, inner j 1..i, telo O(1). Ukupno?",
        'options': [
          "Θ(n)",
          "Θ(n log n)",
          "Θ(n²)",
          "Θ(n³)"
        ],
        'answer': 2,
        'explain': "Σi = n(n+1)/2 = Θ(n²)."
      }
    ]
  },
  'rast-funkcija': {
    'title': "Poređenje rasta funkcija",
    'questions': [
      {
        'q': "Koji niz je tačan (≺ = sporije raste)?",
        'options': [
          "n ≺ log n ≺ n²",
          "log n ≺ n ≺ n log n ≺ n²",
          "n² ≺ n log n ≺ n",
          "2^n ≺ n ≺ log n"
        ],
        'answer': 1,
        'explain': "Klasična hijerarhija rasta."
      },
      {
        'q': "Šta znači f(n) = Θ(g(n))?",
        'options': [
          "f raste brže od g",
          "f i g se poklapaju do konstante",
          "f raste sporije od g",
          "f i g nisu uporedive"
        ],
        'answer': 1,
        'explain': "Θ = i gornja i donja granica."
      },
      {
        'q': "Šta je veće za veliko n?",
        'options': [
          "n log n",
          "n²",
          "n",
          "log n"
        ],
        'answer': 1,
        'explain': "Kvadrat pobeđuje n log n."
      },
      {
        'q': "Eksponencijalni rast:",
        'options': [
          "n²",
          "n log n",
          "2^n",
          "n!"
        ],
        'answer': 2,
        'explain': "Eksponencijalno ≺ faktorijelno; oboje brže od bilo kog polinomijala."
      }
    ]
  },
  'master-teorem': {
    'title': "Master teorem (teorija)",
    'questions': [
      {
        'q': "T(n) = 4·T(n/2) + n. Koliko je n^(log₂ 4)?",
        'options': [
          "n",
          "n log n",
          "n²",
          "√n"
        ],
        'answer': 2,
        'explain': "log₂ 4 = 2, zato n²."
      },
      {
        'q': "Slučaj 2 Master teorema: f(n) =",
        'options': [
          "O(n^(log_b a − ε))",
          "Θ(n^(log_b a))",
          "Ω(n^(log_b a + ε))",
          "Θ(n log n)"
        ],
        'answer': 1,
        'explain': "Koren i lišće jednako teški → dobijamo faktor log n."
      },
      {
        'q': "Slučaj 3 zahteva i uslov regularnosti:",
        'options': [
          "a·f(n) ≤ c·n",
          "a·f(n/b) ≤ c·f(n), c < 1",
          "f(n) ≤ n^log_b a",
          "b·f(n) ≥ f(n/b)"
        ],
        'answer': 1,
        'explain': "Dečji posao mora da opada dovoljno brzo."
      },
      {
        'q': "Ako je f(n) = n², a b = 2, a = 2 — koji slučaj?",
        'options': [
          "1",
          "2",
          "3",
          "ne može se rešiti"
        ],
        'answer': 2,
        'explain': "n² = Ω(n^(1+1)), regularnost važi (c = 1/2)."
      }
    ]
  },
  'master-primeri': {
    'title': "Master teorem (primeri)",
    'questions': [
      {
        'q': "T(n) = 9·T(n/3) + n je:",
        'options': [
          "Θ(n)",
          "Θ(n log n)",
          "Θ(n²)",
          "Θ(n³)"
        ],
        'answer': 2,
        'explain': "log₃ 9 = 2, f(n) = n = O(n^(2−1)) → slučaj 1."
      },
      {
        'q': "T(n) = 8·T(n/2) + n² je:",
        'options': [
          "Θ(n²)",
          "Θ(n³)",
          "Θ(n log n)",
          "Θ(n log² n)"
        ],
        'answer': 1,
        'explain': "log₂ 8 = 3, f(n) = n² → slučaj 1 → Θ(n³)."
      },
      {
        'q': "T(n) = 2·T(n/2) + n je:",
        'options': [
          "Θ(n)",
          "Θ(n log n)",
          "Θ(n²)",
          "Θ(log n)"
        ],
        'answer': 1,
        'explain': "log₂ 2 = 1, f(n) = Θ(n) → slučaj 2 → Θ(n log n)."
      },
      {
        'q': "Fibonacci Fn = Fn−1 + Fn−2 je:",
        'options': [
          "Θ(n)",
          "Θ(n²)",
          "Θ(φⁿ)",
          "Θ(log n)"
        ],
        'answer': 2,
        'explain': "Zlatni rez φ ≈ 1.618 — eksponencijalno."
      }
    ]
  },
  'stablo-poziva': {
    'title': "Dokaz: stablo poziva",
    'questions': [
      {
        'q': "U stablu poziva za T(n) = a·T(n/b) + f(n), nivo i sadrži:",
        'options': [
          "i čvorova",
          "aⁱ čvorova",
          "bⁱ čvorova",
          "log i čvorova"
        ],
        'answer': 1,
        'explain': "Svaki čvor se grana u a dece."
      },
      {
        'q': "Visina stabla poziva za n → 1 je:",
        'options': [
          "n",
          "log_b n",
          "a log_b n",
          "b log_b a"
        ],
        'answer': 1,
        'explain': "Problem se deli sa b dok ne dođe do 1."
      },
      {
        'q': "Za T(n) = 2T(n/2) + n ukupni rad je:",
        'options': [
          "Θ(n)",
          "Θ(n log n)",
          "Θ(n²)",
          "Θ(log n)"
        ],
        'answer': 1,
        'explain': "log₂ n nivoa × n posla = Θ(n log n)."
      },
      {
        'q': "Dokaz indukcijom koristi princip:",
        'options': [
          "pretpostavi za n i izvedi za n+1",
          "pretpostavi za n/b i izvedi za n",
          "pretpostavi za n² i izvedi za n",
          "pretpostavi za 1 i izvedi za 0"
        ],
        'answer': 1,
        'explain': "Rekurzivni korak ide ka dečjem problemu."
      }
    ]
  },
  'stek': {
    'title': "Stek (LIFO)",
    'questions': [
      {
        'q': "Stek radi po principu:",
        'options': [
          "FIFO",
          "LIFO",
          "prioritetno",
          "slučajno"
        ],
        'answer': 1,
        'explain': "Last in, first out — kao špil karata."
      },
      {
        'q': "push/pop na steku su:",
        'options': [
          "O(1)",
          "O(log n)",
          "O(n)",
          "O(n²)"
        ],
        'answer': 0,
        'explain': "Samo pomeranje vrha steka."
      },
      {
        'q': "Posle push(1), push(2), push(3), pop(), top() vraća:",
        'options': [
          "1",
          "2",
          "3",
          "prazno"
        ],
        'answer': 1,
        'explain': "Skine se 3, vrh je 2."
      },
      {
        'q': "Ne koristi se za:",
        'options': [
          "funkcijske pozive",
          "undo",
          "parsiranje zagrada",
          "BFS u širinu"
        ],
        'answer': 3,
        'explain': "BFS koristi red — FIFO."
      }
    ]
  },
  'red': {
    'title': "Red (FIFO)",
    'questions': [
      {
        'q': "Red radi po principu:",
        'options': [
          "LIFO",
          "FIFO",
          "prioritet",
          "slučajan"
        ],
        'answer': 1,
        'explain': "First in, first out."
      },
      {
        'q': "enqueue/dequeue su O(1) ako koristimo:",
        'options': [
          "običan niz sa pomeranjem",
          "kružni bafer head/tail",
          "stek",
          "matricu susedstva"
        ],
        'answer': 1,
        'explain': "Kružni pokazivači izbegavaju pomeranje."
      },
      {
        'q': "Posle enqueue(1), enqueue(2), dequeue(), front() vraća:",
        'options': [
          "1",
          "2",
          "3",
          "prazno"
        ],
        'answer': 1,
        'explain': "Skine se 1; čelo je 2."
      },
      {
        'q': "Red je osnova za:",
        'options': [
          "DFS",
          "BFS",
          "merge sort",
          "binarnu pretragu"
        ],
        'answer': 1,
        'explain': "Pretraga u širinu koristi FIFO red."
      }
    ]
  },
  'deque': {
    'title': "Deque — dvostruki red",
    'questions': [
      {
        'q': "Deque dozvoljava:",
        'options': [
          "samo ubacivanje na kraj",
          "rad sa oba kraja",
          "samo brisanje sa čela",
          "rad samo sa sredine"
        ],
        'answer': 1,
        'explain': "Double-ended queue."
      },
      {
        'q': "Deque se koristi u:",
        'options': [
          "0-1 BFS",
          "quick sort",
          "heap sort",
          "binarnoj pretrazi"
        ],
        'answer': 0,
        'explain': "0-te težine se guraju na čelo."
      },
      {
        'q': "Sve deque operacije su:",
        'options': [
          "O(n)",
          "O(log n)",
          "O(1)",
          "O(n log n)"
        ],
        'answer': 2,
        'explain': "Direktna manipulacija krajevima."
      },
      {
        'q': "Deque pokriva kao specijalne slučajeve:",
        'options': [
          "stek i red",
          "heap i stek",
          "red i matricu",
          "graf i stek"
        ],
        'answer': 0,
        'explain': "Oba kraja dostupna su i za LIFO i za FIFO."
      }
    ]
  },
  'max-stack': {
    'title': "Zadatak: MaxStack i niz",
    'questions': [
      {
        'q': "MaxStack.GetMax() je:",
        'options': [
          "O(n)",
          "O(log n)",
          "O(1)",
          "O(n²)"
        ],
        'answer': 2,
        'explain': "Vrh maxs steka je odgovor."
      },
      {
        'q': "Posle push(5), push(58), push(12), GetMax() vraća:",
        'options': [
          "5",
          "12",
          "58",
          "13"
        ],
        'answer': 2,
        'explain': "58 je maksimum."
      },
      {
        'q': "Posle push(5), push(58), pop(), GetMax() vraća:",
        'options': [
          "5",
          "58",
          "12",
          "prazno"
        ],
        'answer': 0,
        'explain': "58 je skinut, maxs vraća 5."
      },
      {
        'q': "maxs stek čuva:",
        'options': [
          "sve elemente",
          "istoriju maksimuma",
          "tekući maksimum za svaku dubinu",
          "samo prvi element"
        ],
        'answer': 2,
        'explain': "maxs.Peek() = maksimum čitavog steka u tom trenutku."
      }
    ]
  },
  'zagrade': {
    'title': "Zadatak: uravnotežene zagrade",
    'questions': [
      {
        'q': "Algoritam koristi:",
        'options': [
          "red",
          "stek",
          "deque",
          "matricu"
        ],
        'answer': 1,
        'explain': "Poslednja otvorena — prva zatvorena."
      },
      {
        'q': "Za \"(a[b{c}])\" rezultat je:",
        'options': [
          "neuravnoteženo",
          "uravnoteženo",
          "greška pri izvršavanju",
          "ne može se odlučiti"
        ],
        'answer': 1,
        'explain': "Parovi su upareni po redu."
      },
      {
        'q': "Na kraju algoritma, stek mora biti:",
        'options': [
          "pun",
          "sa jednim elementom",
          "prazan",
          "bilo kakav"
        ],
        'answer': 2,
        'explain': "Sve otvorene zagrade moraju biti zatvorene."
      },
      {
        'q': "Složenost je:",
        'options': [
          "O(n log n)",
          "O(n²)",
          "O(n)",
          "O(log n)"
        ],
        'answer': 2,
        'explain': "Jedan prolaz + O(1) po operaciji."
      }
    ]
  },
  'grafovi': {
    'title': "Grafovi — reprezentacije",
    'questions': [
      {
        'q': "Kompletni graf K₄ ima grana:",
        'options': [
          "4",
          "6",
          "8",
          "12"
        ],
        'answer': 1,
        'explain': "n(n−1)/2 = 4·3/2 = 6."
      },
      {
        'q': "Matrica susedstva za retki graf je:",
        'options': [
          "odlična",
          "mekana",
          "memorijski skupa",
          "brža od liste"
        ],
        'answer': 2,
        'explain': "O(n²) — retki grafovi gube prostor."
      },
      {
        'q': "Suma stepena svih čvorova je:",
        'options': [
          "|E|",
          "2·|E|",
          "n(n−1)",
          "|V|"
        ],
        'answer': 1,
        'explain': "Handshake: svaka grana doprinosi 2."
      },
      {
        'q': "Lista susedstva zauzima:",
        'options': [
          "O(n²)",
          "O(n + m)",
          "O(m²)",
          "O(n log n)"
        ],
        'answer': 1,
        'explain': "n ključeva + m unosa."
      }
    ]
  },
  'usmereni-graf': {
    'title': "Zadatak: usmereni graf",
    'questions': [
      {
        'q': "Kod usmerenog grafa A[i][j] ≠ A[j][i] je moguće jer:",
        'options': [
          "grane imaju smer",
          "matrice su spore",
          "grafovi nisu povezani",
          "čvorovi imaju težine"
        ],
        'answer': 0,
        'explain': "Smer grane (i→j) ≠ (j→i)."
      },
      {
        'q': "Izlazni stepen čvora 1 u E ⊇ {(1,2),(1,3)} je:",
        'options': [
          "1",
          "2",
          "3",
          "0"
        ],
        'answer': 1,
        'explain': "Dve grane izlaze iz 1."
      },
      {
        'q': "Ciklus u E = {(1,2),(1,3),(2,3),(3,4),(4,2),(4,5),(5,5)} je:",
        'options': [
          "1→2→3",
          "2→3→4→2",
          "1→3→4",
          "4→5→4"
        ],
        'answer': 1,
        'explain': "2→3, 3→4, 4→2 — zatvoren krug."
      },
      {
        'q': "Lista susedstva za čvor 4 je:",
        'options': [
          "[2, 5]",
          "[5]",
          "[3]",
          "[1, 3]"
        ],
        'answer': 0,
        'explain': "Iz 4 izlaze grane 4→2 i 4→5."
      }
    ]
  }
}

const FINAL_EXAM = {
  "title": "Završni ispit — Algoritmi i strukture podataka",
  "passRatio": 0.7,
  "questions": [
    {
      "q": "Hijerarhija rasta (najmanje → najveće):",
      "options": [
        "n ≺ log n ≺ n²",
        "log n ≺ n ≺ n log n ≺ n² ≺ 2^n",
        "n² ≺ n ≺ 2^n",
        "2^n ≺ n log n ≺ n!"
      ],
      "answer": 1,
      "explain": "Klasičan redosled."
    },
    {
      "q": "T(n) = 3·T(n/2) + n log n →",
      "options": [
        "Θ(n)",
        "Θ(n log n)",
        "Θ(n^(log₂ 3))",
        "Θ(n²)"
      ],
      "answer": 2,
      "explain": "log₂ 3 ≈ 1.585; n log n raste sporije od n^1.585 → slučaj 1 → Θ(n^(log₂ 3))."
    },
    {
      "q": "Suma koraka petlje k := 1; while k <= n do k := 2*k je:",
      "options": [
        "Θ(n)",
        "Θ(log n)",
        "Θ(n log n)",
        "Θ(√n)"
      ],
      "answer": 1,
      "explain": "k se udvostručuje."
    },
    {
      "q": "Stek posle push(1), push(2), pop(), push(3), top() vraća:",
      "options": [
        "1",
        "2",
        "3",
        "prazni stek"
      ],
      "answer": 2,
      "explain": "Stek: [1, 3], vrh = 3."
    },
    {
      "q": "Red posle enqueue(7), enqueue(8), dequeue(), enqueue(9) sadrži:",
      "options": [
        "[7, 8, 9]",
        "[8, 9]",
        "[9]",
        "[7, 9]"
      ],
      "answer": 1,
      "explain": "Skida se 7; kreće se sa 8."
    },
    {
      "q": "Kompletni graf K₅ ima grana:",
      "options": [
        "5",
        "10",
        "20",
        "25"
      ],
      "answer": 1,
      "explain": "5·4/2 = 10."
    },
    {
      "q": "Lista susedstva zauzima:",
      "options": [
        "O(n²)",
        "O(n + m)",
        "O(m log n)",
        "O(n log n)"
      ],
      "answer": 1,
      "explain": "Optimalna za retke grafove."
    },
    {
      "q": "Uravnoteženost \"([{}])\":",
      "options": [
        "uravnoteženo",
        "neuravnoteženo",
        "sintaksna greška",
        "ne može se odlučiti"
      ],
      "answer": 0,
      "explain": "Parovi se zatvaraju obrnutim redom."
    },
    {
      "q": "MaxStack sa nizom [5, 58, 12]: GetMax() posle pop() vraca:",
      "options": [
        "12",
        "5",
        "58",
        "greška"
      ],
      "answer": 1,
      "explain": "58 uklonjen → maksimum ostaje 5."
    },
    {
      "q": "Za T(n) = 9·T(n/3) + n rezultat je:",
      "options": [
        "Θ(n)",
        "Θ(n log n)",
        "Θ(n²)",
        "Θ(n³)"
      ],
      "answer": 2,
      "explain": "Master slučaj 1 → Θ(n^(log₃ 9)) = Θ(n²)."
    }
  ]
};
