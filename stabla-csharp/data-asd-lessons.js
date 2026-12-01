/* Lekcije — Algoritmi i strukture podataka
   %FIG:<ključ>% se zamenjuju SVG figurama (stek, red, deque, grafovi, stablo poziva). */
'use strict';

const LESSONS = [
  { id: 'analiza-petlji', title: 'Analiza petlji', minutes: 8, html: `
<p class="lead">Pre nego što program napišeš „kako dođe“, nauči da <strong>prebrojiš</strong> njegov rad — broj koraka kao funkcija veličine ulaza <code>n</code>.</p>
<h3>Osnovna ideja</h3>
<p>Ne računamo sekunde nego <em>broj izvršenih instrukcija</em>. Konstante odbacujemo; zanima nas samo kako raste sa <code>n</code>. Oznaka <code>T(n)</code> je broj koraka za ulaz veličine <code>n</code>.</p>
<pre class="code"><span class="ln">1</span> for i := 1 to n do      <span class="cm">// telo se izvrši n puta</span>
<span class="ln">2</span>     c := c + 1</pre>
<p><code>T(n) = n · O(1) = Θ(n)</code> — linearna složenost.</p>
<h3>Ugnježdene petlje — metod zbiranja</h3>
<pre class="code"><span class="ln">1</span> for i := 1 to n do
<span class="ln">2</span>     for j := 1 to i do
<span class="ln">3</span>         A := i + j</pre>
<p>Unutrašnja petlja se izvršava <code>i</code> puta za svako <code>i</code>:</p>
<pre class="code">T(n) = Σ<sub>i=1..n</sub> i = n(n+1)/2 = (n² + n)/2 → <strong>Θ(n²)</strong></pre>
<p>Ako telo ima konstantan posao <code>c</code>, dobijaš: <code>Θ(c·n²) = Θ(n²)</code>.</p>
<h3>Petlja koja menja korak eksponencijalno</h3>
<pre class="code"><span class="ln">1</span> k := 1
<span class="ln">2</span> while k &lt;= n do
<span class="ln">3</span>     k := 2 * k</pre>
<p><code>k</code> prolazi 1, 2, 4, 8, … — dostiže <code>n</code> posle <code>⌈log₂ n⌉</code> koraka: <code>T(n) = Θ(log n)</code>.</p>
<h3>Metoda suma — recept iz beležaka</h3>
<ol>
  <li>Napiši <code>T(n)</code> kao <code>početni deo + Σ (rad po iteraciji)</code>.</li>
  <li>Izračunaj zbir koristeći poznate formule: <code>Σ₁ = n</code>, <code>Σi = n(n+1)/2</code>, <code>Σi² = n(n+1)(2n+1)/6</code>.</li>
  <li>Odbaci konstante i niže stepene — ostane vodeći član.</li>
</ol>
<div class="callout"><strong>Zapamti:</strong> jedna petlja = <code>Θ(n)</code>; ugnježdene zavisne = <code>Θ(n²)</code>; udvostručavanje = <code>Θ(log n)</code>. Sume se računaju po formulama, ne „na osećaj“.</div>` },

  { id: 'rast-funkcija', title: 'Poređenje rasta funkcija', minutes: 6, html: `
<p class="lead">Kad je <code>n</code> dovoljno veliko, neke funkcije jednostavno „pobeđuju“ druge — bez obzira na konstante. Ta hijerarhija je srce asinptotske analize.</p>
<h3>Hijerarhija rasta</h3>
<pre class="code">log n  ≺  n  ≺  n log n  ≺  n²  ≺  n³  ≺  2^n  ≺  n!</pre>
<ul>
  <li><code>log n</code> — deli ulaz na pola (binarna pretraga);</li>
  <li><code>n</code> — svaki element jednom (linearni pregled);</li>
  <li><code>n log n</code> — npr. merge sort;</li>
  <li><code>n²</code> — ugnježdene petlje;</li>
  <li><code>2^n</code> i <code>n!</code> — eksponencijalno: ispravno samo za malene <code>n</code>.</li>
</ul>
<h3>Tri oznake</h3>
<div class="defbox"><strong>O(n)</strong> — gornja granica (najviše ovoliko), <strong>Ω(n)</strong> — donja granica (najmanje ovoliko), <strong>Θ(n)</strong> — i jedno i drugo (tačno ovoliko do konstante).</div>
<p>U beleškama se koristi beložnačni govor: <code>f(n) = O(g(n))</code>, <code>f(n) = Ω(g(n))</code>, <code>f(n) = Θ(g(n))</code> — „f je Θ od g“.</p>
<h3>Zašto je ovo bitno pre koda</h3>
<p>Ako zadatak dopušta <code>n = 10⁵</code>, <code>Θ(n²) = 10¹⁰</code> koraka — predugo. Znajući hijerarhiju, biraš algoritam pre nego što ga implementiraš.</p>
<div class="callout"><strong>Zapamti:</strong> konstante i niži stepeni ne menjaju klasu: <code>3n² + 2n + 100 = Θ(n²)</code>. Poređenje sudi po vodećem članu.</div>` },

  { id: 'master-teorem', title: 'Master teorem (teorija)', minutes: 9, html: `
<p class="lead">Master teorem (teorema „velikog majstora“) rešava cele klase rekurentnih jednačina <em>bez</em> razvijanja po koracima — samo pogledom na <code>a</code>, <code>b</code> i <code>f(n)</code>.</p>
<div class="defbox"><strong>Oblik:</strong> <code>T(n) = a · T(n / b) + f(n)</code>, gde je <code>a ≥ 1</code> i <code>b &gt; 1</code> konstanti, a <code>f(n)</code> pozitivan funkcija (cena deljenja na <code>a</code> delova + kombinovanja).</div>
<h3>Ključno poređenje</h3>
<p>Izračunaj <code>log_b a</code> — eksponent „samoopterećenja“ — i uporedi <code>f(n)</code> sa <code>n^(log_b a)</code>.</p>
<table class="tbl">
  <thead><tr><th>Slučaj</th><th>Uslov</th><th>Rezultat</th></tr></thead>
  <tbody>
    <tr><td><strong>1</strong></td><td><code>f(n) = O(n^(log_b a − ε))</code>, ε &gt; 0</td><td><code>T(n) = Θ(n^(log_b a))</code></td></tr>
    <tr><td><strong>2</strong></td><td><code>f(n) = Θ(n^(log_b a))</code></td><td><code>T(n) = Θ(n^(log_b a) · log n)</code></td></tr>
    <tr><td><strong>3</strong></td><td><code>f(n) = Ω(n^(log_b a + ε))</code>, ε &gt; 0, i <strong>regularnost</strong>: <code>a·f(n/b) ≤ c·f(n)</code> za neko <code>c &lt; 1</code></td><td><code>T(n) = Θ(f(n))</code></td></tr>
  </tbody>
</table>
<h3>Zašto redovno pomisli na regularnost?</h3>
<p>Treći slučaj kaže: „čvorni posao opada dovoljno brzo da celo stablo čini dominira koren posla“. Uslov <code>a·f(n/b) ≤ c·f(n)</code> to matematički garantuje — bez njega zaključak ne važi.</p>
<h3>Kako čitati beleške</h3>
<ol>
  <li>Identifikuj <code>a</code> i <code>b</code> iz rekurentne veze.</li>
  <li>Izračunaj <code>n^(log_b a)</code> — to je „rad lišća“.</li>
  <li>Uporedi sa <code>f(n)</code> i izaberi slučaj.</li>
  <li>Ispiši <code>Θ</code>-rezultat.</li>
</ol>
<div class="callout"><strong>Zapamti:</strong> konstante <code>a</code> i <code>b</code> odlučuju; <code>log_b a</code> je „težina lišća“; <code>f(n)</code> je „težina korena“. Poređenje te dve težine bira slučaj.</div>` },

  { id: 'master-primeri', title: 'Master teorem (primeri)', minutes: 10, html: `
<p class="lead">Pet obrađenih primera iz beležaka — isti recept, različiti brojevi. Svaki prati četiri koraka iz prethodne lekcije.</p>
%FIG:rekurzija%
<h3>① T(n) = 9·T(n/3) + n</h3>
<pre class="code">a = 9, b = 3 → n^(log₃ 9) = n²
f(n) = n = O(n^(2−1))   → slučaj 1
<strong>T(n) = Θ(n²)</strong></pre>
<h3>② T(n) = T(2n) + 1</h3>
<pre class="code">a = 1, b = 2 → n^(log₂ 1) = n⁰ = 1
f(n) = 1 = Θ(n^0)      → slučaj 2
<strong>T(n) = Θ(log n)</strong></pre>
<h3>③ T(n) = 8·T(n/2) + n²</h3>
<pre class="code">a = 8, b = 2 → n^(log₂ 8) = n³
f(n) = n² = O(n^(3−1))  → slučaj 1
<strong>T(n) = Θ(n³)</strong></pre>
<h3>④ T(n) = 2·T(n/2) + n²</h3>
<pre class="code">a = 2, b = 2 → n^(log₂ 2) = n¹
f(n) = n² = Ω(n^(1+1))  → slučaj 3
regularnost: 2·(n/2)² = n²/2 ≤ c·n², c = 1/2 ✓
<strong>T(n) = Θ(n²)</strong></pre>
<h3>⑤ T(n) = 3·T(n/4) + n log n</h3>
<pre class="code">a = 3, b = 4 → n^(log₄ 3) ≈ n^0.79
f(n) = n log n = Ω(n^(0.79+ε)), ε ≈ 0.2 → slučaj 3
<strong>T(n) = Θ(n log n)</strong></pre>
<h3>Fibonacci i zlatni rez</h3>
<pre class="code">Fn = Fn−1 + Fn−2   ⇒   Fn ≈ φⁿ / √5
φ = (1 + √5)/2 ≈ 1.618   → <strong>Θ(φⁿ)</strong> — eksponencijalno!</pre>
<p>Nacrtano stablo poziva objašnjava zašto naivna Fibonacci rekurzija eksplodira: isti pozivi se ponavljaju u mnogim granama.</p>
<div class="callout"><strong>Zapamti svež pristup:</strong> najpre <code>log_b a</code> (rad lišća), zatim poređenje sa <code>f(n)</code> (rad korena) — slučaj se bira sam od sebe.</div>` },

  { id: 'stablo-poziva', title: 'Dokaz: stablo poziva', minutes: 8, html: `
<p class="lead">Zašto Master teorem radi? Zato što rekurzivni pozivi formiraju <strong>stablo</strong> — i zbir posla po nivovima daje ukupnu složenost.</p>
%FIG:stablo-poziva%
<h3>Struktura stabla za T(n) = a·T(n/b) + f(n)</h3>
<ul>
  <li><strong>Koren:</strong> jedan čvor, veličina problema <code>n</code>, rad <code>f(n)</code>;</li>
  <li><strong>Nivo i:</strong> tačno <code>aⁱ</code> čvorova, svaki veličine <code>n / bⁱ</code>, rad po čvoru <code>f(n / bⁱ)</code>;</li>
  <li><strong>Visina:</strong> <code>log_b n</code> — do problema veličine 1.</li>
</ul>
<h3>Zbir po nivoima (primer T(n) = 2T(n/2) + n)</h3>
<pre class="code">nivo 0:   n          = n
nivo 1:   2·(n/2)    = n
nivo 2:   4·(n/4)    = n
...
nivo log₂n: n·1      = n
ukupno: (log₂ n + 1)·n = <strong>Θ(n log n)</strong></pre>
<h3>Dokaz indukcijom (sketch)</h3>
<ol>
  <li><strong>Baza:</strong> za malo <code>n</code> tvrđenje trivijalno važi.</li>
  <li><strong>Korak:</strong> pretpostavi da <code>T(n/b) ≤ k·f</code>-ograničenje; uvrsti i pokaži da važi za <code>n</code>.</li>
  <li>Konstante se biraju da nejednakost zatvori.</li>
</ol>
<p>U beleškama se isti pristup koristi i za <em>donju</em> granicu (Ω) — posebno u slučaju 3, gde se pokazuje da „dovoljno malo dete“ ostavlja dominantnu granu u korenu.</p>
<div class="callout"><strong>Zapamti:</strong> stablo poziva je „računica iza Master teorema“ — svaki nivo nosi <code>n</code>-posao; broj nivoa je <code>log_b n</code>.</div>` },

  { id: 'stek', num: 6, title: 'Stek (LIFO)', minutes: 6, html: `
<p class="lead">Stek je uređena kolekcija u kojoj se ubacuje i vadi <em>samo sa vrha</em> — kao špil karata. Last in, first out.</p>
%FIG:stek%
<h3>Operacije — sve O(1)</h3>
<table class="tbl">
  <thead><tr><th>Operacija</th><th>Šta radi</th><th>Složenost</th></tr></thead>
  <tbody>
    <tr><td><code>push(x)</code></td><td>postavlja <code>x</code> na vrh</td><td>O(1)</td></tr>
    <tr><td><code>pop()</code></td><td>skida i vraća vrh</td><td>O(1)</td></tr>
    <tr><td><code>top() / peek()</code></td><td>čita vrh bez skidanja</td><td>O(1)</td></tr>
    <tr><td><code>empty()</code></td><td>da li je prazan</td><td>O(1)</td></tr>
  </tbody>
</table>
<h3>Implementacija u C — niz + pokazivač</h3>
<pre class="code"><span class="ln">1</span> #define MAX 100
<span class="ln">2</span> int stack[MAX];
<span class="ln">3</span> int top = -1;
<span class="ln">4</span>
<span class="ln">5</span> void push(int x) { stack[++top] = x; }      <span class="cm">// O(1)</span>
<span class="ln">6</span> int  pop()      { return stack[top--]; }    <span class="cm">// O(1)</span>
<span class="ln">7</span> int  peek()     { return stack[top]; }      <span class="cm">// O(1)</span>
<span class="ln">8</span> int  empty()    { return top == -1; }</pre>
<p>Kao u beleškama: <code>push(x)</code> pomera vrh nagore i upisuje; <code>pop()</code> samo pomera vrh nadole — memorija se ne čisti, samo se pregazi.</p>
<h3>Gde se stek koristi</h3>
<ul>
  <li><strong>funkcijski pozivi</strong> — povratna adresa na steku;</li>
  <li><strong>undo</strong> — poslednja radnja prva nazad;</li>
  <li><strong>uravnotežene zagrade</strong> i parsiranje izraza;</li>
  <li><strong>rekurzija</strong> — implicitno (vidi lekciju <em>Stablo poziva</em>).</li>
</ul>
<div class="callout"><strong>Zapamti:</strong> stek ne pamti „redosled umetanja“ — pamti samo vrh. Ako trebaš najstariji element — to nije stek.</div>` },

  { id: 'red', title: 'Red (FIFO)', minutes: 6, html: `
<p class="lead">Red je suprotna strana iste medalje: ubacuje se na kraj, vadi sa čela. First in, first out — kao red u prodavnici.</p>
%FIG:red%
<h3>Operacije — sve O(1)</h3>
<table class="tbl">
  <thead><tr><th>Operacija</th><th>Šta radi</th><th>Složenost</th></tr></thead>
  <tbody>
    <tr><td><code>enqueue(x)</code></td><td>umeće na kraj reda</td><td>O(1)</td></tr>
    <tr><td><code>dequeue()</code></td><td>skida i vraća čelo</td><td>O(1)</td></tr>
    <tr><td><code>front() / peek()</code></td><td>čita čelo reda</td><td>O(1)</td></tr>
  </tbody>
</table>
<h3>Kružni bafer — kako se izbegne pomeranje</h3>
<p>Ako umesto pomaka svih elemenata koristimo dva pokazivača <code>head</code> i <code>tail</code> koji se kreću <em>kružno</em> (mod veličina niza), i ubacivanje i uzimanje ostaju <code>O(1)</code>.</p>
<pre class="code">enqueue(x): a[tail] = x; tail = (tail + 1) mod N
dequeue():  x = a[head]; head = (head + 1) mod N</pre>
<h3>Gde se red koristi</h3>
<ul>
  <li><strong>BFS</strong> (pretraga u širinu) — otkriveni čvorovi se obrađuju redosledom otkrivanja;</li>
  <li><strong>raspoređivanje poslova</strong> — CPU, štampači, redosledi;</li>
  <li><strong>med-bafer</strong> između proizvođača i potrošača podataka.</li>
</ul>
<div class="callout"><strong>Zapamti:</strong> stek = obrnuti redosled (naopako), red = isti redosled (ravno napred). Biraj prema tome čiji ti podatak prvi treba.</div>` },

  { id: 'deque', title: 'Deque — dvostruki red', minutes: 6, html: `
<p class="lead">Deque (double-ended queue) dozvoljava rad sa <em>oba</em> kraja — i umetanje i brisanje sa čela i sa kraja.</p>
%FIG:deque%
<h3>Operacije — sve O(1)</h3>
<table class="tbl">
  <thead><tr><th>Operacija</th><th>Šta radi</th></tr></thead>
  <tbody>
    <tr><td><code>push_front(x) / push_back(x)</code></td><td>umetanje na čelo ili kraj</td></tr>
    <tr><td><code>pop_front() / pop_back()</code></td><td>brisanje sa čela ili kraja</td></tr>
    <tr><td><code>peek_front() / peek_back()</code></td><td>čitanje bez brisanja</td></tr>
  </tbody>
</table>
<h3>Zašto je deque poseban</h3>
<p>Dvostrana dostupnost pokriva i stek i red kao specijalne slučajeve, a otvara i algoritme u kojima se „najbolji kandidat“ skida sa jednog kraja a novi podaci ulaze sa drugog — na primer <strong>sliding window maximum</strong> i optimizovani <strong>BFS</strong> varijanti (kao u beležkama: deque reda <code>[b, e, b, a, c, d]</code>).</p>
<h3>Veza sa BFS</h3>
<p>Klasični BFS koristi red (<code>dequeue</code>/<code>enqueue</code>). Deque proširuje ideju: bira se <em>sa kog kraja</em> se obrađuje sledeći element, što omogućava 0–1 težine (0-vodičke ivice se guraju na čelo) bez prioriteta/heap-a.</p>
<div class="callout"><strong>Zapamti:</strong> deque = jedan niz, dva kraja, nula pomeranja — sve operacije O(1). Kad problem traži „na oba kraja“ — to je deque.</div>` },

  { id: 'max-stack', title: 'Zadatak: MaxStack i niz', minutes: 9, html: `
<p class="lead">Zadatak iz beležaka: data je sekvenca brojeva <code>[5, 58, 12, 4, 2, 13, 18, 1, 8]</code>. Napraviti strukturu koja u svakom trenutku vraća <strong>maksimum svega što je do sada umetnuto</strong> — u O(1).</p>
<h3>Ideja: stek maksimuma</h3>
<p>Pored glavnog steka čuvamo i stek <code>maxStack</code> sa istorijom maksimuma: pri <code>push(x)</code> guramo <code>x</code> ili tekući maksimum, šta god je veće; pri <code>pop()</code> oba skidaju sinhorizovano.</p>
<pre class="code"><span class="ln">1</span> class MaxStack
<span class="ln">2</span> {
<span class="ln">3</span>     Stack&lt;int&gt; data = new(), maxs = new();
<span class="ln">4</span>     void Push(int x) {
<span class="ln">5</span>         data.Push(x);
<span class="ln">6</span>         maxs.Push(maxs.Count == 0 ? x : Math.Max(x, maxs.Peek()));
<span class="ln">7</span>     }
<span class="ln">8</span>     int Pop() { maxs.Pop(); return data.Pop(); }
<span class="ln">9</span>     int GetMax() =&gt; maxs.Peek();   <span class="cm">// O(1)</span>
<span class="ln">10</span> }</pre>
<h3>Trag kroz niz iz beležaka</h3>
<pre class="code">ubaci:  5   58  12  4   2   13  18  1   8
max:    5   58  58  58  58  58  58  58  58   <span class="cm">// GetMax() = 58</span></pre>
<p>Lepo svojstvo: maksimum ostaje <code>58</code> bez obzira na kasnije pop-ove dok se ne skine i sam <code>58</code> — tada <code>maxs</code> vraća prethodni maksimum.</p>
<h3>Varijanta sa ulaza (zadaci 3–5 iz beležaka)</h3>
<ul>
  <li><strong>Čitanje n brojeva</strong>: <code>for</code> petlja + <code>readInt()</code>, svaki push u stek;</li>
  <li><strong>Brojanje slova i cifara</strong> u stringu: isti skelet sa dva brojača i <code>char.IsLetter / char.IsDigit</code>;</li>
  <li><strong>Ispis maksimuma posle svakog unosa</strong>: <code>Console.WriteLine(st.GetMax())</code>.</li>
</ul>
<div class="callout"><strong>Zapamti:</strong> „maksimum do sada“ je stanje po čvoru istorije — čuvaj ga uz svaki push i dobijaš O(1) upit zauvek.</div>` },

  { id: 'zagrade', title: 'Zadatak: uravnotežene zagrade', minutes: 7, html: `
<p class="lead">Zadatak iz beležaka: pročitaj string i odluči da li su zagrade uravnotežene — svaka otvorena ima svoj zatvoreni par u pravom redosledu.</p>
<h3>Algoritam — stek + inverse()</h3>
<ol>
  <li>Čitaj karakter po karakter.</li>
  <li>Ako je otvorena zagrada <code>( [ {</code> — guraj je na stek.</li>
  <li>Ako je zatvorena <code>) ] }</code> — pogledaj vrh steka: mora biti njoj <em>odgovarajuća</em> otvorena zagrada (preko <code>inverse()</code>); inače — neuravnoteženo.</li>
  <li>Na kraju stek mora biti prazan.</li>
</ol>
<pre class="code"><span class="ln">1</span> static char Inverse(char c) =&gt; c switch {
<span class="ln">2</span>     '(' =&gt; ')',  '[' =&gt; ']',  '{' =&gt; '}',
<span class="ln">3</span>     _ =&gt; '?'
<span class="ln">4</span> };
<span class="ln">5</span>
<span class="ln">6</span> static bool Uravnotezeno(string s) {
<span class="ln">7</span>     var st = new Stack&lt;char&gt;();
<span class="ln">8</span>     foreach (var c in s) {
<span class="ln">9</span>         if (c == '(' || c == '[' || c == '{') st.Push(c);
<span class="ln">10</span>        else if (st.Count == 0 || Inverse(st.Pop()) != c) return false;
<span class="ln">11</span>    }
<span class="ln">12</span>    return st.Count == 0;
<span class="ln">13</span> }</pre>
<p>Iz beležaka: <code>inverse</code> preslikava <code>(→)</code>, <code>[→]</code>, <code>{→}</code>; na kraju <code>st.empty()</code> mora važiti — inače nisu uravnotežene.</p>
<h3>Primeri</h3>
<table class="tbl">
  <thead><tr><th>Ulaz</th><th>Rezultat</th></tr></thead>
  <tbody>
    <tr><td><code>(a[b{c}])</code></td><td>✅ uravnoteženo</td></tr>
    <tr><td><code>([)]</code></td><td>❌ <code>)</code> nailazi na vrh steka <code>[</code> — ne odgovarajući par</td></tr>
    <tr><td><code>(((</code></td><td>❌ stek na kraju nije prazan</td></tr>
    <tr><td><code>a + b</code></td><td>✅ (nema otvorenih — sve je u redu)</td></tr>
  </tbody>
</table>
<p><strong>Složenost:</strong> svaki karakter obrađujemo jednom; svaka operacija sa stekom je O(1) ⇒ ukupno <code>O(n)</code>, memorija <code>O(n)</code>.</p>
<div class="callout"><strong>Zapamti:</strong> red parova uvek ide „poslednja otvorena — prva zatvorena“ — to je upravo stek. Redosled zavisan problem = stek.</div>` },

  { id: 'grafovi', title: 'Grafovi — reprezentacije', minutes: 8, html: `
<p class="lead">Graf <code>G = (V, E)</code> — konačan skup čvorova i grana. Dva standardna načina da ga spremimo u memoriju; izbor menja i cenu i brzinu algoritama.</p>
%FIG:graf%
<h3>Matrica susedstva</h3>
<pre class="code">     a  b  c  d
a  [ 0  1  0  0 ]
b  [ 1  0  1  1 ]
c  [ 0  1  0  1 ]
d  [ 0  1  1  0 ]</pre>
<ul>
  <li><code>A[i][j] = 1</code> ako postoji grana između <code>i</code> i <code>j</code>;</li>
  <li>provera da li grana postoji: <code>O(1)</code>; prostor: <code>O(n²)</code>;</li>
  <li>dobra za <strong>guste</strong> grafove.</li>
</ul>
<h3>Lista susedstva</h3>
<pre class="code">a → [b]
b → [a, c, d]
c → [b, d]
d → [b, c]</pre>
<ul>
  <li>prostor: <code>O(n + m)</code>, gde je <code>m = |E|</code>;</li>
  <li>obići sve susede čvora <code>v</code>: <code>O(deg(v))</code>;</li>
  <li>dobra za <strong>retke</strong> grafove — većina realnih mreža.</li>
</ul>
<h3>Koliko grana ima graf?</h3>
<ul>
  <li><strong>Kompletni graf</strong> <code>K_n</code>: <code>|E| = n(n−1)/2</code> (svaki par vezan) — iz beležaka: <code>K₄ → 6</code>, <code>K₆ → 15</code>;</li>
  <li><strong>Suma stepena</strong> svih čvorova <code>Σ deg(v) = 2·|E|</code> — svaka grana broji dva kraja;</li>
  <li><strong>Stablo</strong> je povezan graf bez ciklusa: <code>|E| = |V| − 1</code>;</li>
  <li>za retke grafove je <code>|E| = O(n)</code> — to je ono <code>O(n)</code> iz beležaka („zbir redova u listi = m“).</li>
</ul>
<div class="callout"><strong>Zapamti:</strong> matrica za brzu proveru „postoji li grana“, lista za jeftin obilazak. Ređi graf ⇒ lista; puniji graf ⇒ matrica.</div>` },

  { id: 'usmereni-graf', title: 'Zadatak: usmereni graf', minutes: 9, html: `
<p class="lead">Zadatak 2 iz beležaka (prepričan čisto): dat je usmereni graf <code>E = {(1,2), (1,3), (2,3), (3,4), (4,2), (4,5), (5,5)}</code>.</p>
%FIG:usmereni%
<h3>a) Nacrtaj i pročitaj grane</h3>
<p>Čvor 5 ima petlju (<code>5 → 5</code>). Čvor 2 i čvor 3 se uzajamno vode u krug preko <code>2 → 3</code> i nazad kroz <code>3 → 4 → 2</code>.</p>
<h3>b) Matrica susedstva (5×5)</h3>
<pre class="code">     1  2  3  4  5
1  [ 0  1  1  0  0 ]
2  [ 0  0  1  0  0 ]
3  [ 0  0  0  1  0 ]
4  [ 0  1  0  0  1 ]
5  [ 0  0  0  0  1 ]</pre>
<h3>c) Lista susedstva</h3>
<pre class="code">1 → [2, 3]
2 → [3]
3 → [4]
4 → [2, 5]
5 → [5]</pre>
<h3>d) Ulazni i izlazni stepen</h3>
<table class="tbl">
  <thead><tr><th>čvor</th><th>ulazni</th><th>izlazni</th></tr></thead>
  <tbody>
    <tr><td>1</td><td>0</td><td>2</td></tr>
    <tr><td>2</td><td>2 (1, 4)</td><td>1</td></tr>
    <tr><td>3</td><td>2 (1, 2)</td><td>1</td></tr>
    <tr><td>4</td><td>1 (3)</td><td>2</td></tr>
    <tr><td>5</td><td>2 (4, 5)</td><td>1</td></tr>
  </tbody>
</table>
<h3>e) Ciklus u grafu</h3>
<p><code>2 → 3 → 4 → 2</code> — kreće se od 2, kroz 3 u 4, nazad u 2. Najmanji ciklus dužine 3.</p>
<h3>f) Put od 1 do 5</h3>
<p><code>1 → 3 → 4 → 5</code> — ili <code>1 → 2 → 3 → 4 → 5</code>. Oba su validni putevi.</p>
<div class="callout"><strong>Zapamti:</strong> kod usmerenog grafa <code>A[i][j] ≠ A[j][i]</code> — pravac grane je podatak. Zato suma izlaznih stepena = suma ulaznih = <code>|E|</code>.</div>` },
];

const LESSON_INDEX = Object.fromEntries(LESSONS.map(l => [l.id, l]));
